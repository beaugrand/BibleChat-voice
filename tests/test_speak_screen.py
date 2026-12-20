"""📢 The iPhone's Speak Screen (the floating arrow) must read the open Study Path or Prayer page, not the Bible page hidden
under it (20 December 2026).

Runs the real phone page in a browser (Playwright with Chrome or Chromium; skipped if not installed). While Study Paths or
Prayers is open, the header and the Bible page behind it are inert and aria-hidden; back on Read they are normal again.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402

ROOT = base.ROOT


class SpeakScreenFilesTest(unittest.TestCase):
    def test_the_page_behind_is_hidden_while_a_page_is_open(self):
        s = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
        for need in ('["pathsView", "prayView"]', "el.inert = open", 'setAttribute("aria-hidden", "true")', "MutationObserver(sync)"):
            self.assertIn(need, s, "index.html lacks " + need)


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class SpeakScreenBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def test_only_the_open_page_is_readable(self):
        errors = []
        state = "() => ({main: document.querySelector('main').inert, top: document.getElementById('top').inert, tabs: document.getElementById('tabs').inert, " \
                "mainAria: document.querySelector('main').getAttribute('aria-hidden')})"
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            s = pg.evaluate(state)
            self.assertFalse(s["main"] or s["top"], "the Bible page is inert before anything is open")
            pg.click("text=Study Paths >> nth=0"); pg.wait_for_selector("#pvFind", timeout=15000)
            s = pg.evaluate(state)
            self.assertTrue(s["main"] and s["top"], "Study Paths is open but the Bible page behind it can still be read: %r" % s)
            self.assertEqual(s["mainAria"], "true")
            self.assertFalse(s["tabs"], "the tab bar must stay usable")
            pg.click("text=Pray >> nth=-1"); pg.wait_for_selector(".pr-find", timeout=15000)
            s = pg.evaluate(state)
            self.assertTrue(s["main"] and s["top"], "Prayers is open but the Bible page behind it can still be read: %r" % s)
            pg.click("#tabs button[data-tab=read]"); pg.wait_for_timeout(600)
            s = pg.evaluate(state)
            self.assertFalse(s["main"] or s["top"], "back on Read the Bible page is still inert: %r" % s)
            self.assertIsNone(s["mainAria"])
            b.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
