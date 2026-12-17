"""17 December 2026: (1) 💡 the Bible Lens tips dialog before the camera first opens, with "Do not show this again" and a
Tips link on Home; (2) the "Voice mode is off" line at the top of Home with a Turn it on link. Runs the real page in a
browser (skipped if Playwright and Chrome are missing)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class TipsAndVoiceSwitchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def page(self, p, init=""):
        b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 390, "height": 780})
        self.errors = []
        pg.on("pageerror", lambda e: self.errors.append(str(e)))
        if init:
            pg.add_init_script(init)
        pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
        pg.wait_for_timeout(2500)
        return b, pg

    def test_tips_first_time_then_never_again(self):
        with base.sync_playwright() as p:
            b, pg = self.page(p)
            pg.click("#lensBig")
            pg.wait_for_selector("#lensBody [data-tipsok]", timeout=5000)
            text = pg.inner_text("#lensBody")
            for tip in ("level and steady", "Press the page flat", "just one column", "inside the frame", "good light"):
                self.assertIn(tip, text)
            # OK without the box ticked: the camera opens, and the tips come back next time
            with pg.expect_file_chooser(timeout=5000):
                pg.click("[data-tipsok]")
            pg.click("#lensBig")
            pg.wait_for_selector("#lensBody [data-tipsok]", timeout=5000)
            pg.check("#lensTipsNo")
            with pg.expect_file_chooser(timeout=5000):
                pg.click("[data-tipsok]")
            # now remembered on this phone: the next tap goes straight to the camera
            with pg.expect_file_chooser(timeout=5000):
                pg.click("#lensBig")
            self.assertTrue(pg.evaluate("document.getElementById('lensSheet').hidden"))
            # the small Tips link brings them back; OK only closes them (no camera)
            pg.click("#lensTips")
            pg.wait_for_selector("#lensBody [data-tipsok]", timeout=5000)
            pg.click("[data-tipsok]")
            self.assertTrue(pg.evaluate("document.getElementById('lensSheet').hidden"))
            b.close()
        self.assertEqual(self.errors, [])

    def test_voice_mode_off_line_and_way_back(self):
        with base.sync_playwright() as p:
            b, pg = self.page(p, "try{localStorage.setItem('bcw.voiceStart','false')}catch(e){}")
            self.assertTrue(pg.is_visible("#voiceOff"), "the 'Voice mode is off' line is not on Home")
            self.assertIn("Turn it on", pg.inner_text("#voiceOff"))
            pg.click("#voiceOn")
            self.assertFalse(pg.is_visible("#voiceOff"))
            self.assertTrue(pg.is_checked("#talkStart"))
            self.assertEqual(pg.evaluate("localStorage.getItem('bcw.voiceStart')"), "true")
            self.assertFalse(pg.evaluate("document.getElementById('talkBox').classList.contains('compact')"))
            pg.uncheck("#talkStart")   # and the checkbox still turns it off again
            self.assertTrue(pg.is_visible("#voiceOff"))
            b.close()
        self.assertEqual(self.errors, [])

    def test_voice_mode_on_has_no_off_line(self):
        with base.sync_playwright() as p:
            b, pg = self.page(p)
            self.assertFalse(pg.is_visible("#voiceOff"))
            b.close()


if __name__ == "__main__":
    unittest.main()
