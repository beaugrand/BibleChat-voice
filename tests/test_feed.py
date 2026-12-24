"""📱 The Home deck (web/feed.js, web/feed.json): Home in two halves. The two big buttons stay on top; the cards under
them are swiped sideways. The pure parts (the day's order, the prayer excerpt, the verse list) run in Node; the page
itself runs in a browser (skipped if Playwright and Chrome are missing)."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


HARNESS = r"""
const fs = require("fs"), dir = process.argv[1];
global.window = global; global.document = {};
const BCFeed = require(dir + "/feed.js");
const out = {};
// 1. the same day gives the same order; another day another order
const pools = () => ({new: {items: [{id:"a"},{id:"b"}], firstInOrder: true}, path: {items: [{id:"p1"},{id:"p2"},{id:"p3"}]},
                      prayer: {items: [{id:"r1"},{id:"r2"}]}, verse: {items: [{id:"v1"},{id:"v2"},{id:"v3"}]}});
const run = seed => { const s = BCFeed.makeStream(pools(), BCFeed.rng(BCFeed.seedOf(seed))), o = []; for(let i = 0; i < 40; i++){ const x = s.next(); o.push(x.kind + ":" + x.item.id); } return o; };
out.same = JSON.stringify(run("2026-12-19")) === JSON.stringify(run("2026-12-19"));
out.other = JSON.stringify(run("2026-12-19")) !== JSON.stringify(run("2026-12-20"));
const a = run("2026-12-19");
out.firstKinds = a.slice(0, 6).map(x => x.split(":")[0]);
out.newFirst = a.filter(x => x.startsWith("new:")).slice(0, 2);          // hand-written cards first, in the file's order (newest first)
out.noneTwice = a.every((x, i) => i === 0 || x !== a[i - 1]);
out.neverRunsDry = a.length === 40;
// 2. a pool that is empty is skipped, and a stream with nothing ends
const s2 = BCFeed.makeStream({new: {items: []}, path: {items: [{id:"p"}]}, prayer: {items: []}, verse: {items: []}}, BCFeed.rng(1));
out.onlyPaths = [s2.next().kind, s2.next().kind];
const s3 = BCFeed.makeStream({new: {items: []}, path: {items: []}, prayer: {items: []}, verse: {items: []}}, BCFeed.rng(1));
out.empty = s3.next();
// 3. the prayer excerpt ends at a sentence or a word, never in the middle of one
const long = "Lord, You are my shepherd. I shall not want. You make me lie down in green pastures, You lead me beside quiet waters, You restore my soul and guide me in paths of righteousness for Your name's sake, even when I walk through the valley.";
out.excerptShort = BCFeed.excerpt("Short prayer.", 220);
out.excerptList = BCFeed.excerpt(["One.", "Two."], 220);
out.excerptLong = BCFeed.excerpt(long, 120);
// 4. verses from the prayers: one chapter, three verses at most, no repeats, no whole chapters
const parse = r => { const m = /^(.+) (\d+):(\d+)(?:-(\d+))?$/.exec(r); if(!m) return /^(.+) (\d+)$/.test(r) ? {book: RegExp.$1, c1: +RegExp.$2, c2: +RegExp.$2, v1: null, v2: null} : null;
  return {book: m[1], c1: +m[2], c2: +m[2], v1: +m[3], v2: +(m[4] || m[3])}; };
const items = BCFeed.verseItems([{refs: ["Psalms 91:1-9", "Psalms 91:1-9", "John 3:16", "Psalms 23"]}, {refs: ["John 3:16"]}], parse);
out.verses = items.map(x => [x.book, x.ch, x.v1, x.v2]);
out.constants = [BCFeed.BATCH, BCFeed.MAX_CARDS, BCFeed.PATTERN.join(",")];
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class FeedLogicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        got = subprocess.run(["node", "-e", HARNESS, WEB], capture_output=True, text=True, timeout=60)
        assert got.returncode == 0, got.stderr
        cls.r = json.loads(got.stdout.strip().splitlines()[-1])

    def test_a_day_has_one_order(self):
        self.assertTrue(self.r["same"])
        self.assertTrue(self.r["other"])

    def test_pattern_new_cards_first_and_no_repeats(self):
        self.assertEqual(self.r["firstKinds"], ["path", "verse", "prayer", "verse", "path", "verse"])
        self.assertEqual(self.r["newFirst"], [])   # announcements are not in the swipe row
        self.assertTrue(self.r["noneTwice"])
        self.assertTrue(self.r["neverRunsDry"])

    def test_empty_lists_are_skipped(self):
        self.assertEqual(self.r["onlyPaths"], ["path", "path"])
        self.assertIsNone(self.r["empty"])

    def test_prayer_excerpt(self):
        self.assertEqual(self.r["excerptShort"], "Short prayer.")
        self.assertEqual(self.r["excerptList"], "One. Two.")
        x = self.r["excerptLong"]
        self.assertTrue(x.endswith(".") or x.endswith("…"))      # a sentence, or a word then "…"
        self.assertLessEqual(len(x), 121)
        self.assertIn(x.rstrip("…"), "Lord, You are my shepherd. I shall not want. You make me lie down in green pastures, You lead me beside quiet waters, You restore my soul")
        self.assertFalse(x.rstrip("…").endswith(("gr", "rest", "pas")))   # never in the middle of a word

    def test_verses_from_prayers(self):
        self.assertEqual(self.r["verses"], [["Psalms", 91, 1, 3], ["John", 3, 16, 16]])

    def test_constants(self):
        self.assertEqual(self.r["constants"], [6, 120, "path,verse,prayer,verse"])


class FeedFilesTest(unittest.TestCase):
    def test_hand_written_cards_are_dated_and_complete(self):
        d = json.loads(read("web", "feed.json"))
        ids = [c["id"] for c in d["cards"]]
        self.assertEqual(len(ids), len(set(ids)))
        news = [c for c in d["cards"] if c["kind"] == "new"]
        self.assertEqual([c["date"] for c in news], sorted((c["date"] for c in news), reverse=True))   # newest first
        paths = {p["id"] for p in json.loads(read("web", "paths", "index.json"))}
        for c in d["cards"]:
            for k in ("title", "text", "icon"):
                self.assertTrue(c.get(k), (c["id"], k))
            a = c["action"]
            self.assertIn(a["type"], ("paths", "path", "prayers", "prayer", "lens", "link", "video"))
            if a["type"] == "path":
                self.assertIn(a["target"], paths)
            if a["type"] == "link":
                self.assertTrue(os.path.exists(os.path.join(WEB, a["target"])), a["target"])

    def test_page_wiring(self):
        s = read("web", "index.html")
        self.assertIn('<script src="feed.js"></script>', s)
        self.assertIn("BCFeed.mount({", s)
        self.assertIn("if(bible) BCFeed.ready();", s)
        home = s[s.index('<section id="v-home"'):s.index("<!-- READ -->")]
        for part in ('id="homeTop"', 'id="homeDeck"', 'id="homeFeed"', 'id="deckPrev"', 'id="deckNext"', "Swipe sideways"):
            self.assertIn(part, home, part)
        # the two big buttons come before everything that scrolls
        self.assertLess(home.index('id="talkBtn"'), home.index('id="homeDeck"'))
        self.assertLess(home.index('id="lensBig"'), home.index('id="homeDeck"'))
        self.assertIn("#homeFeed{display:flex", s)
        self.assertIn("scroll-snap-type:x mandatory", s)

    def test_kept_offline_and_published(self):
        self.assertIn('"feed.js", "feed.json"', read("web", "sw.js"))
        self.assertIn('"feed.js", "feed.json"', read("web", "build_study.py"))

    def test_never_invents_text(self):
        f = read("web", "feed.js")
        self.assertNotIn("Math.random", f)          # the order comes from the day, so it does not jump about
        self.assertIn("A.verse(", f)                # a verse card is drawn from the open Bible, or not at all
        self.assertNotIn("fetch(\"http", f)         # nothing is sent anywhere


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class FeedPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def home(self, p, w=390, h=780):
        b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": w, "height": h})
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        pg.add_init_script("try{localStorage.setItem('bcw.fundShown','1')}catch(e){}")
        pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
        pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
        pg.wait_for_selector("#homeFeed > .slide", timeout=10000)
        pg.wait_for_timeout(1500)
        return b, pg

    def test_two_halves_and_sideways_deck(self):
        with base.sync_playwright() as p:
            b, pg = self.home(p)
            r = pg.evaluate("""() => { const q = s => document.querySelector(s).getBoundingClientRect(), f = document.getElementById('homeFeed');
              return {talk: q('#talkBtn'), lens: q('#lensBig'), deck: q('#homeDeck'), tabs: q('#tabs'), top: q('#top'),
                      sideways: f.scrollWidth > f.clientWidth * 3, vertical: getComputedStyle(f).overflowY, slides: f.querySelectorAll(':scope > .slide').length}; }""")
            # both big buttons are on top, side by side, and still big (about 150 px or more across)
            self.assertLess(r["talk"]["top"], r["deck"]["top"])
            self.assertAlmostEqual(r["talk"]["top"], r["lens"]["top"], delta=4)
            self.assertGreaterEqual(r["talk"]["width"], 140)
            self.assertGreaterEqual(r["lens"]["width"], 140)
            # the deck takes the lower half and ends above the tab bar
            self.assertLessEqual(r["deck"]["bottom"], r["tabs"]["top"] + 3)
            self.assertGreaterEqual(r["deck"]["height"], 250)
            self.assertTrue(r["sideways"])
            self.assertEqual(r["vertical"], "hidden")
            # the verse of the day and today's prayer are the first cards, and the first new card is in the first few
            first = pg.evaluate("[...document.querySelectorAll('#homeFeed > .slide')].slice(0, 5).map(s => s.firstElementChild.id || s.firstElementChild.className)")
            self.assertEqual(first[:2], ["votd", "prayToday"])
            # then the new prayer's card, and after it a study path
            self.assertIn("Freedom in Messiah", pg.evaluate("document.querySelectorAll('#homeFeed > .slide')[2].textContent"))
            self.assertTrue(pg.evaluate("!!document.querySelectorAll('#homeFeed > .slide')[2].querySelector('[data-act=prayer]')"))
            self.assertTrue(pg.evaluate("document.querySelectorAll('#homeFeed > .slide')[3].matches('.post') || !!document.querySelectorAll('#homeFeed > .slide')[3].querySelector('.post')"))
            # only verses, prayers and study paths are swiped; everything else is under the row
            for i in ("newsCard", "homeCover", "lensRow"):
                self.assertTrue(pg.evaluate("!!document.querySelector('#homeMore #%s')" % i), i)
            self.assertGreater(pg.evaluate("document.querySelectorAll('#newsList article').length"), 3)
            self.assertEqual(pg.evaluate("document.querySelectorAll('#homeFeed [data-act=lens], #homeFeed [data-act=video]').length"), 0)
            b.close()
        self.assertEqual(self.errors, [])

    def test_arrows_move_the_deck_and_more_cards_load(self):
        with base.sync_playwright() as p:
            b, pg = self.home(p)
            before = pg.evaluate("document.getElementById('homeFeed').scrollLeft")
            pg.click("#deckNext")
            pg.wait_for_timeout(900)
            self.assertGreater(pg.evaluate("document.getElementById('homeFeed').scrollLeft"), before + 100)
            pg.click("#deckPrev")
            pg.wait_for_timeout(900)
            n0 = pg.evaluate("document.querySelectorAll('#homeFeed > .slide').length")
            for _ in range(8):
                pg.evaluate("document.getElementById('homeFeed').scrollBy(3000, 0)")
                pg.wait_for_timeout(250)
            self.assertGreater(pg.evaluate("document.querySelectorAll('#homeFeed > .slide').length"), n0 + 6)
            b.close()
        self.assertEqual(self.errors, [])

    def test_deck_ends_and_goes_back_to_the_buttons(self):
        with base.sync_playwright() as p:
            b, pg = self.home(p)
            for _ in range(60):
                pg.evaluate("document.getElementById('homeFeed').scrollBy(5000, 0)")
                pg.wait_for_timeout(120)
                if pg.evaluate("!!document.querySelector('.fd-end')"):
                    break
            cards = pg.evaluate("document.querySelectorAll('#homeFeed > .slide').length")
            self.assertTrue(pg.evaluate("!!document.querySelector('.fd-end')"), "the deck never ended")
            self.assertLessEqual(cards, 120 + 12)   # 120 made cards plus the cards Home already had
            pg.evaluate("document.querySelector('.fd-end [data-act=top]').click()")
            self.assertEqual(pg.evaluate("document.activeElement.id"), "talkBtn")
            b.close()
        self.assertEqual(self.errors, [])

    def test_verse_cards_hold_real_verses_of_the_open_bible(self):
        with base.sync_playwright() as p:
            b, pg = self.home(p)
            for _ in range(6):
                pg.evaluate("document.getElementById('homeFeed').scrollBy(3000, 0)")
                pg.wait_for_timeout(250)
            got = pg.evaluate("""() => [...document.querySelectorAll('#homeFeed .fd blockquote')].map(q => [q.textContent, q.parentElement.querySelector('.fd-ref').textContent])""")
            self.assertTrue(got, "no verse card appeared")
            for text, ref in got:
                self.assertGreater(len(text.strip()), 10)
                self.assertRegex(ref, r"\d+:\d+")
            b.close()
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
