"""↔ Study Paths and Prayers: an open section shows its cards in one row you swipe sideways (16 December 2026).

Runs the real phone page in a browser (Playwright with Chrome or Chromium; skipped if not installed). The row must scroll
sideways, say so plainly (a "swipe" line, a round › button, a fading right edge) and lose those cues at the far end.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402

ROOT = base.ROOT
CSS_NEEDS = ("overflow-x:auto", ".sw-next", ".sw-hint", "mask-image")


class SwipeRowsFilesTest(unittest.TestCase):
    def test_both_lists_have_the_swipe_row(self):
        for f in ("paths.js", "prayers.js"):
            s = open(os.path.join(ROOT, "web", f), encoding="utf-8").read()
            for need in CSS_NEEDS + ("wireSwipe()",):
                self.assertIn(need, s, f + " lacks " + need)
        self.assertIn("Swipe sideways for more", open(os.path.join(ROOT, "web", "i18n.js"), encoding="utf-8").read())


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class SwipeRowsBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def _check_row(self, pg, sec_sel, grid_sel):
        pg.evaluate("s => { const d = [...document.querySelectorAll(s)].find(x => x.querySelector('%s > *:nth-child(3)')) || document.querySelector(s); d.open = true; d.scrollIntoView(); }" % grid_sel.split(">")[-1].strip() if False else
                    "s => { const ds = [...document.querySelectorAll(s)]; const d = ds.find(x => x.querySelectorAll('.pv-pc, .pr-card').length > 2) || ds[0]; d.open = true; d.id = 'swT'; d.scrollIntoView(); }", sec_sel)
        pg.wait_for_timeout(600)
        info = pg.evaluate("""() => { const d = document.getElementById('swT'), g = d.querySelector(':scope > .pv-grid, :scope > .pr-grid');
          const cs = getComputedStyle(g), b = d.querySelector('.sw-next');
          return {flex: cs.display, wide: g.scrollWidth > g.clientWidth + 6, more: d.classList.contains('sw-more'),
                  btn: !!b && getComputedStyle(b).display !== 'none', hint: getComputedStyle(d.querySelector('.sw-hint')).display !== 'none'}; }""")
        self.assertEqual(info["flex"], "flex")
        self.assertTrue(info["wide"], "the cards do not run past the right edge")
        self.assertTrue(info["more"] and info["btn"] and info["hint"], "no clear 'more to the right' cue: %r" % info)
        pg.screenshot(path=os.path.join(os.environ.get("TMPDIR", "/tmp"), "swipe_%s.png" % sec_sel.split(".")[-1]))
        pg.click("#swT .sw-next"); pg.wait_for_timeout(700)
        moved = pg.evaluate("document.querySelector('#swT > .pv-grid, #swT > .pr-grid').scrollLeft")
        self.assertGreater(moved, 50, "the › button did not move the row")
        pg.evaluate("() => { const g = document.querySelector('#swT > .pv-grid, #swT > .pr-grid'); g.scrollLeft = g.scrollWidth; }")
        pg.wait_for_timeout(400)
        self.assertFalse(pg.evaluate("document.getElementById('swT').classList.contains('sw-more')"), "the cues stay at the far end")

    def test_paths_and_prayers_rows(self):
        errors = []
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.click("text=Study Paths >> nth=0"); pg.wait_for_selector("#pvFind", timeout=15000)
            self._check_row(pg, "details.pv-tsec", "")
            # search results run down the page, not sideways
            pg.fill("#pvFind", "the"); pg.wait_for_timeout(500)
            r = pg.evaluate("""() => { const d = [...document.querySelectorAll('details.pv-tsec')].find(x => !x.hidden), g = d.querySelector('.pv-grid');
              return {disp: getComputedStyle(g).display, ox: getComputedStyle(g).overflowX, more: d.classList.contains('sw-more')}; }""")
            self.assertEqual(r["disp"], "grid"); self.assertEqual(r["ox"], "visible"); self.assertFalse(r["more"])
            pg.fill("#pvFind", ""); pg.wait_for_timeout(300)
            pg.click("text=Pray >> nth=-1"); pg.wait_for_selector(".pr-find", timeout=15000)
            self._check_row(pg, "details.pr-tsec", "")
            pg.fill(".pr-find", "the"); pg.wait_for_timeout(600)
            r = pg.evaluate("""() => { const d = document.querySelector('details.pr-tsec'), g = d.querySelector('.pr-grid');
              return {disp: getComputedStyle(g).display, ox: getComputedStyle(g).overflowX, more: d.classList.contains('sw-more')}; }""")
            self.assertEqual(r["disp"], "grid"); self.assertEqual(r["ox"], "visible"); self.assertFalse(r["more"])
            b.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
