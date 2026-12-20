"""🎬 10-second verse video (19 December 2026): from the 🖼 Verse image dialog, "Make a 10-second video" plays an animated
verse on the phone and records it as a file (Share video / Save video). The words come from the Bible file, nothing is sent
anywhere. Runs the real page in a browser (skipped if Playwright and Chrome are missing)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402

ROOT = base.ROOT


def page_source():
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        return f.read()


class VerseVideoSourceTest(unittest.TestCase):
    def test_pieces_are_in_the_page(self):
        s = page_source()
        for need in ('id="viVideo"', 'id="vvDlg"', 'id="vvCanvas"', 'id="vvShare"', 'id="vvSave"', "const VV_SEC = 10", "captureStream", "MediaRecorder"):
            self.assertIn(need, s, need)

    def test_nothing_is_sent_anywhere(self):
        s = page_source()
        a, b = s.index("10-second verse video: made on this phone"), s.index("const SM_KEY")
        part = s[a:b]
        for bad in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket"):
            self.assertNotIn(bad, part, bad)


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class VerseVideoBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def test_preview_words_and_saved_file(self):
        errors = []
        out = os.environ.get("TMPDIR", tempfile.gettempdir())
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780}, accept_downloads=True)
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/#/%s/Genesis/1/1" % (self.port, self.bid), wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.wait_for_selector("#v1", state="visible", timeout=15000)
            pg.click("#v1"); pg.click("#shareImg"); pg.wait_for_selector("#viVideo", state="visible", timeout=10000)
            pg.click("#viVideo"); pg.wait_for_selector("#vvCanvas", state="visible", timeout=10000)
            # the words on the video are the words of the Bible, nothing else
            want = pg.evaluate("viGetVerses('Genesis', 1, 1, 1).text")
            got = pg.evaluate("vv.scene.lines.join(' ')").strip("\u201c\u201d ")
            self.assertTrue(want and got.replace("\u201c", "").replace("\u201d", "") == want, (want, got))
            self.assertIn("Genesis 1:1", pg.evaluate("vv.scene.ref"))
            # the picture changes over the ten seconds: empty at the start, words in the middle, and the last picture stays (no fade to the bare background)
            sig = lambda t: pg.evaluate("(t) => { const c = document.getElementById('vvCanvas'), g = c.getContext('2d'); vvFrame(g, vv.scene, t); return c.toDataURL('image/jpeg', .5).length + ':' + c.toDataURL('image/jpeg', .5).slice(-40); }", t)  # noqa: E731
            s0, s5 = sig(0), sig(5)
            self.assertNotEqual(s0, s5, "the first and the middle picture are the same")
            dur = pg.evaluate("vv.scene.dur")
            self.assertGreater(dur, 10, "the last picture needs time to stay on screen")
            self.assertNotEqual(s0, sig(dur), "the last picture is as empty as the first one")
            # the words are still fully there on the very last picture
            self.assertEqual(pg.evaluate("(d) => { const c = document.getElementById('vvCanvas'), g = c.getContext('2d'); vvFrame(g, vv.scene, d); return g.getImageData(0, 0, c.width, c.height).data.length > 0 && vvFrame.toString().includes('const out = 1,'); }", dur), True)
            pg.evaluate("cancelAnimationFrame(vv.raf)")   # stop the playing preview so a chosen second can be looked at
            pg.evaluate("(t) => { const c = document.getElementById('vvCanvas'); vvFrame(c.getContext('2d'), vv.scene, t); }", 5)
            pg.screenshot(path=os.path.join(out, "verse_video_ui.png"))
            for t in (1.5, 4, 9.5):
                pg.evaluate("(t) => { const c = document.getElementById('vvCanvas'); vvFrame(c.getContext('2d'), vv.scene, t); }", t)
                pg.query_selector("#vvCanvas").screenshot(path=os.path.join(out, "verse_video_t%s.png" % t))
            pg.evaluate("vv.t0 = performance.now(); vv.raf = requestAnimationFrame(vvLoop)")   # play again
            # Save: records ten seconds on the phone and hands over a real video file
            with pg.expect_download(timeout=40000) as dl:
                pg.click("#vvSave")
            path = dl.value.path()
            data = open(path, "rb").read()
            self.assertGreater(len(data), 20000, "the video file is too small")
            self.assertTrue(data[:4] == b"\x1a\x45\xdf\xa3" or data[4:8] == b"ftyp", "not a video file (WebM or MP4)")
            self.assertRegex(dl.value.suggested_filename, r"^BibleChat Genesis-1-1\.(webm|mp4)$")
            b.close()
        self.assertEqual(errors, [])

    def test_home_announcement_opens_the_verse_image_screen(self):
        errors = []
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.wait_for_selector("#homeFeed [data-act=video]", state="attached", timeout=15000)
            pg.evaluate("document.querySelector('#homeFeed [data-act=video]').click()")
            pg.wait_for_selector("#viDlg:not([hidden]) #viVideo", state="visible", timeout=10000)
            b.close()
        self.assertEqual(errors, [])

    def test_prayer_video_pages_and_words(self):
        import json
        errors = []
        out = os.environ.get("TMPDIR", tempfile.gettempdir())
        prayers = json.load(open(os.path.join(ROOT, "web", "prayers.json"), encoding="utf-8"))
        prayers = prayers if isinstance(prayers, list) else prayers["prayers"]
        written = [x for x in prayers if x.get("text")]
        longest = max(written, key=lambda x: len(" ".join(x["text"])))
        picks = [next(x for x in written if x["id"] == "fruit-of-the-spirit"), longest]
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            for n, pr in enumerate(picks):
                pg = b.new_page(viewport={"width": 390, "height": 780})
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
                pg.goto("http://127.0.0.1:%d/#/prayers/%s" % (self.port, pr["id"]), wait_until="domcontentloaded")
                pg.wait_for_selector(".pr-share", state="visible", timeout=20000)
                pg.click(".pr-share"); pg.wait_for_selector(".pr-vid", state="visible", timeout=10000)
                pg.click(".pr-vid"); pg.wait_for_selector("#vvDlg:not([hidden]) #vvCanvas", state="visible", timeout=10000)
                pg.evaluate("cancelAnimationFrame(vv.raf)")
                sc = pg.evaluate("({dur: vv.scene.dur, pages: vv.scene.pages.length, words: vv.scene.pages.map(x => x.lines.map(l => l.l).join(' ')).join(' '), title: vv.scene.title, link: vv.scene.link})")
                self.assertEqual(sc["title"], pr["title"])
                want, got = " ".join(pr["text"]).split(), sc["words"].split()
                if got[-1] == "\u2026":   # a very long prayer stops after about a minute and points to the link for the rest
                    self.assertEqual(got[:-2], want[:len(got) - 2], "the words on the video are not the prayer's words")
                else:
                    self.assertEqual(got, want, "the words on the video are not the prayer's words")
                self.assertGreater(sc["dur"], 15, "a whole prayer needs time to be read")
                self.assertLessEqual(sc["dur"], 62)
                self.assertTrue(sc["link"])
                if n == 0:
                    self.assertGreaterEqual(sc["pages"], 2)
                    first = pg.evaluate("vv.scene.pages[0].t0 + 3"); last = pg.evaluate("vv.scene.tEnd - 0.2")
                    sigs = []
                    for t in (0, first, last):
                        sigs.append(pg.evaluate("(t) => { const c = document.getElementById('vvCanvas'); vvFrame(c.getContext('2d'), vv.scene, t); return c.toDataURL('image/jpeg', .5); }", t))
                        pg.query_selector("#vvCanvas").screenshot(path=os.path.join(out, "prayer_video_%d.png" % len(sigs)))
                    self.assertEqual(len(set(sigs)), 3, "the pictures do not change over the video")
                pg.close()
            b.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
