"""📷 Bible Lens on the phone (web/lens.js, web/build_ocr.py): photograph a printed Bible page, find the verse, read it aloud.

The matching tests run web/lens.js in Node on two Bibles that ship with BibleChat (the Ethiopian Canon and the Yahweh
Edition), with text made to look like what the page reader gives back: verse numbers, a word broken over two lines,
a few misread letters. The page reader itself (Tesseract.js) is checked for where it comes from: only this site."""
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def build_ocr():
    spec = importlib.util.spec_from_file_location("build_ocr", os.path.join(ROOT, "web", "build_ocr.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class LensPageTest(unittest.TestCase):
    def test_home_has_the_lens_button_rear_camera_and_photo_picker(self):
        s = read("web", "index.html")
        home = s[s.index('<section id="v-home"'):s.index("<!-- READ -->")]
        for part in ('id="lensBtn"', "📷 Bible Lens", 'capture="environment"', 'id="lensCam"', 'id="lensLib"',
                     'id="lensPick"', "The photo stays on this phone."):
            self.assertIn(part, home, part)
        self.assertIn('id="lensSheet"', s)
        self.assertIn('<script src="lens.js"></script>', s)
        self.assertLess(s.index('<script src="smart.js"></script>'), s.index('<script src="lens.js"></script>'))

    def test_big_round_lens_button_sits_under_tap_and_talk(self):
        s = read("web", "index.html")
        home = s[s.index('<section id="v-home"'):s.index("<!-- READ -->")]
        box = home[home.index('id="talkBox"'):home.index('id="votd"')]
        # inside the Tap and talk box, after "Type instead" and before the privacy line, so it is near the top of Home
        self.assertLess(box.index('id="talkType"'), box.index('id="lensBig"'))
        self.assertLess(box.index('id="lensBig"'), box.index('id="talkPriv"'))
        self.assertIn("Take a picture of Scripture and let me read it to you", box)
        self.assertIn('class="talkbtn lensbig"', box)           # the same round style as Tap and talk
        # voice mode off: the box is small ("compact"), the big Lens button steps aside and the small entry below Study Paths stays
        self.assertIn(".talk.compact .lensbig{display:none}", s)
        self.assertIn('id="lensBtn"', home)
        self.assertIn('big: $("#lensBig")', s)                  # handed to lens.js, which opens the camera on tap
        js = read("web", "lens.js")
        self.assertIn("if(el.big) el.big.onclick = () => start(true);", js)
        self.assertIn("if(el.big) el.big.hidden = true;", js)   # a phone that cannot read pages shows neither button
        self.assertIn("sayStop(); BCVoice.stop(true);", s)     # the camera opening also stops listening

    def test_listen_stops_after_the_photographed_passage(self):
        s = read("web", "index.html")
        self.assertIn("function sayStart(i, until){", s)
        self.assertIn("if(sayUntil != null && i > sayUntil){", s)
        self.assertIn("sayStart(i1, i2 >= i1 ? i2 : i1)", s)   # lensOpen reads from the first to the last matched verse
        self.assertIn('id="plStop">■ Stop<', s)                # the Stop button of the reading bar

    def test_the_page_reader_comes_only_from_this_site(self):
        js = read("web", "lens.js")
        for part in ('workerPath: abs(base + "worker.min.js")', 'corePath: abs(base + "core")', 'langPath: abs(base + "lang")',
                     "workerBlobURL: false", 'base + "tesseract.min.js"'):
            self.assertIn(part, js, part)
        self.assertNotIn("http", js.replace("location.href", ""))   # no web address at all: nothing from a CDN
        self.assertIn('base: "ocr/"', read("web", "index.html"))

    def test_service_worker_keeps_lens_for_offline_use(self):
        sw = read("web", "sw.js")
        self.assertIn('"lens.js"', sw)
        self.assertIn('const OCR = "bc-ocr-v1"', sw)
        self.assertIn("const ocr = /\\/ocr\\//.test(url.pathname)", sw)
        self.assertIn("[SHELL, DATA, MEANING, STUDY, OCR, VOICE]", sw)   # an app update does not throw the reader away


    def test_framing_step_is_wired(self):
        js = read("web", "lens.js")
        for need in ("async function frame(file)", "lens-box", "data-readbox", "data-readall", "{text: true, blocks: true}", "readable(r && r.data)", "frame(f)"):
            self.assertIn(need, js, need)
        self.assertIn(".lens-box{", read("web", "index.html"))

    def test_site_build_ships_lens(self):
        self.assertIn('"lens.js"', read("web", "build_study.py"))
        self.assertIn("python web/build_ocr.py site", read(".github", "workflows", "pages.yml"))


class BuildOcrTest(unittest.TestCase):
    def test_packages_are_pinned(self):
        m = build_ocr()
        self.assertEqual({p[0] for p in m.PACKAGES}, {"tesseract.js", "tesseract.js-core", "@tesseract.js-data/eng"})
        for pkg, ver, tgz, sha, lic in m.PACKAGES:
            self.assertRegex(sha, r"^[0-9a-f]{64}$")
            self.assertIn(ver, tgz)
            self.assertTrue(m.url(pkg, tgz).startswith("https://registry.npmjs.org/"))
        self.assertIn("lang/eng.traineddata.gz", [f[2] for f in m.FILES])

    def _fake(self, m, folder):
        """three small tarballs with the same inside paths as the real packages"""
        pinned = []
        for pkg, ver, tgz, _sha, lic in m.PACKAGES:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as t:
                inner = [f[1] for f in m.FILES if f[0] == pkg] + [f[1] for f in m.LICENSE_FILES if f[0] == pkg]
                for name in inner:
                    data = ("fake " + name).encode()
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    t.addfile(info, io.BytesIO(data))
            raw = buf.getvalue()
            with open(os.path.join(folder, tgz), "wb") as f:
                f.write(raw)
            pinned.append((pkg, ver, tgz, hashlib.sha256(raw).hexdigest(), lic))
        return pinned

    def test_build_writes_only_checked_files(self):
        m, src, out = build_ocr(), tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            pinned = self._fake(m, src)
            names = m.build(out, src, pinned)
            for dest in [f[2] for f in m.FILES] + ["LICENSES.txt"]:
                self.assertIn(dest, names)
                self.assertTrue(os.path.exists(os.path.join(out, "ocr", *dest.split("/"))), dest)
            self.assertIn("Apache-2.0", read(out, "ocr", "LICENSES.txt"))
            bad = [pinned[0][:3] + ("0" * 64,) + pinned[0][4:]] + pinned[1:]
            with self.assertRaises(SystemExit):   # a changed download is refused
                m.build(tempfile.mkdtemp(), src, bad)
        finally:
            shutil.rmtree(src, ignore_errors=True)
            shutil.rmtree(out, ignore_errors=True)


SCRIPT = r"""
const fs = require("fs"), [lens, dir] = process.argv.slice(1);
const {BCLens} = require(lens), cases = JSON.parse(fs.readFileSync(0, "utf8"));
const src = {eth: BCLens.prepare("eth", JSON.parse(fs.readFileSync(dir + "/eth.json"))),
             yah: BCLens.prepare("yah", JSON.parse(fs.readFileSync(dir + "/yah.json")))};
const out = cases.map(c => { const r = BCLens.match(c.text, c.in.map(i => src[i]), {open: c.open});
  return {sure: r.sure, kind: r.kind, choices: r.choices.map(x => [x.bible, x.book, x.ch, x.v1, x.v2])}; });
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class LensMatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, os.path.join(ROOT, "web"))
        from bibleask.loaders import load_bible
        from build_data import to_web
        cls.tmp = tempfile.mkdtemp()
        cls.bibles = {}
        for f, i in (("eng-ethiopian-canon.zefania.xml", "eth"), ("eng-yahweh-edition.usfx.xml", "yah")):
            web = to_web(load_bible(os.path.join(ROOT, "bibles", f)), i, i)
            cls.bibles[i] = web
            with open(os.path.join(cls.tmp, i + ".json"), "w", encoding="utf-8") as fh:
                json.dump(web, fh)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def v(self, b, book, ch, n):
        bk = next(x for x in self.bibles[b]["books"] if x["n"] == book)
        return next(t for c, vs in bk["c"] if c == ch for x, t in vs if x == n)

    def run_cases(self, cases):
        r = subprocess.run(["node", "-e", SCRIPT, os.path.join(ROOT, "web", "lens.js"), self.tmp],
                           input=json.dumps(cases), capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_matching(self):
        heb = self.v("eth", "Hebrews", 7, 1)
        cases = [
            # a printed paragraph with its verse numbers: the whole paragraph, and nothing it only repeats (John 3:15)
            {"text": "16 " + self.v("eth", "John", 3, 16) + "\n17 " + self.v("eth", "John", 3, 17), "in": ["eth", "yah"], "open": "yah"},
            # misread letters and a word broken over two lines
            {"text": "1 " + heb.replace("king", "kinq").replace("Salem", "Sa-\nlem").replace("priest", "prlest"), "in": ["eth"], "open": "eth"},
            # the open Bible is used when it holds the same place (Psalm 23 printed from the Ethiopian Canon, Yahweh Edition open)
            {"text": " ".join(self.v("eth", "Psalms", 23, n) for n in (1, 2, 3)), "in": ["eth", "yah"], "open": "yah"},
            # a paragraph cut off at the edge of the photo
            {"text": self.v("eth", "Matthew", 5, 3)[15:] + " 4 " + self.v("eth", "Matthew", 5, 4) + " 5 " + self.v("eth", "Matthew", 5, 5), "in": ["eth"], "open": "eth"},
            # too little text, and text that is no verse at all
            {"text": "Page 1203", "in": ["eth"], "open": "eth"},
            {"text": "Copyright notice printed in the United States of America by the publishing company", "in": ["eth"], "open": "eth"},
        ]
        got = self.run_cases(cases)
        self.assertEqual(got[0]["choices"], [["eth", "John", 3, 16, 17]])
        self.assertTrue(got[0]["sure"])
        self.assertEqual(got[1]["choices"][0][1:4], ["Hebrews", 7, 1])
        self.assertTrue(got[1]["sure"])
        self.assertEqual(got[2]["choices"][0], ["yah", "Psalms", 23, 1, 3])
        self.assertEqual(got[3]["choices"][0][1:], ["Matthew", 5, 3, 5])
        self.assertEqual(got[4], {"sure": False, "kind": "none", "choices": []})
        self.assertFalse(got[5]["sure"])


    def test_clipped_page_is_found_whole(self):
        # a page of Matthew 7:7-13 whose lines are clipped at both edges and sprinkled with cross-reference marks: the
        # pieces that match (7:7-9, 11-13) are joined, so the passage starts at verse 7 and is not lost (16 December 2026)
        vs = [(n, self.v("eth", "Matthew", 7, n)) for n in range(7, 14)]
        words = []
        for n, t in vs:
            words += [str(n)] + t.split()
        lines = []
        for i in range(0, len(words), 8):
            ln = words[i:i + 8]
            ln = ln[1:-1] if len(ln) > 5 else ln       # one word lost at each edge
            lines.append(" ".join(ln + ["Lk", "xi.", "a", "b"]))
        got = self.run_cases([{"text": "\n".join(lines), "in": ["eth"], "open": "eth"}])[0]
        self.assertEqual(got["choices"][0][1:4], ["Matthew", 7, 7])
        self.assertGreaterEqual(got["choices"][0][4], 12)

    def test_readable_drops_tiny_and_shaky_words(self):
        script = r"""
const {BCLens} = require(process.argv[1]);
const w = (text, h, confidence) => ({text, confidence, bbox: {x0: 0, y0: 0, x1: 10, y1: h}});
const line = ws => ({words: ws});
const data = {text: "RAW TEXT", blocks: [{paragraphs: [{lines: [
  line([w("Ask,", 20, 90), w("and", 20, 90), w("a", 6, 90), w("it", 20, 90), w("shall", 20, 90), w("b", 20, 90)]),
  line([w("be", 20, 90), w("given", 20, 30), w("you;", 20, 88), w("seek", 20, 91), w("Lk", 7, 88)])]}]}]};
console.log(JSON.stringify([BCLens.readable(data), BCLens.readable({text: "plain words only here"}),
  BCLens.readable({text: "RAW", blocks: [{paragraphs: [{lines: [line([w("x", 3, 10), w("y", 3, 10)])]}]}]})]));
"""
        r = subprocess.run(["node", "-e", script, os.path.join(ROOT, "web", "lens.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        self.assertEqual(got[0], "Ask, and it shall\nbe you; seek")    # the tiny "a" and "Lk", the lone "b" and the shaky "given" are gone
        self.assertEqual(got[1], "plain words only here")             # no word data: the plain text
        self.assertEqual(got[2], "RAW")                               # nearly everything would go: trust the plain text

    def test_only_bible_text_is_shown(self):
        # what Bible Lens opens is a place in a Bible (book, chapter, verses), never the words read from the photo
        got = self.run_cases([{"text": "16 For God so loved the wrld, that he gave his only begotten Son", "in": ["eth"], "open": "eth"}])
        self.assertEqual(got[0]["choices"][0][1:4], ["John", 3, 16])
        self.assertIn("A.verseText(c)", read("web", "lens.js"))


if __name__ == "__main__":
    unittest.main()
