import unittest
import test_search_twice as base


@unittest.skipUnless(base.sync_playwright and base.CHROME, "needs Playwright and Chrome")
class MapLinkBrowserTest(unittest.TestCase):
    """🗺 3D map in Read opens the same chapter on biblelands.app."""

    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def test_link_follows_the_chapter(self):
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.goto("http://127.0.0.1:%d/#/%s/Genesis/12/1" % (self.port, self.bid), wait_until="domcontentloaded")
            pg.wait_for_selector("#mapChap", state="visible", timeout=15000)
            self.assertEqual(pg.get_attribute("#mapChap", "href"), "https://biblelands.app/app?read=genesis.12")
            pg.click("#next")
            self.assertEqual(pg.get_attribute("#mapChap", "href"), "https://biblelands.app/app?read=genesis.13")
            b.close()

    def test_home_announcement_opens_genesis_12(self):
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.click("#moreBelow")
            pg.wait_for_timeout(1000)
            self.assertGreater(pg.evaluate("scrollY"), 0)
            pg.click("#nfTry")
            pg.wait_for_selector("#mapChap", state="visible", timeout=15000)
            self.assertEqual(pg.get_attribute("#mapChap", "href"), "https://biblelands.app/app?read=genesis.12")
            b.close()


if __name__ == "__main__":
    unittest.main()
