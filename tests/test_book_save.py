"""📕💾 On a phone the book is fetched inside the app and saved through the share sheet, never opened over the app."""
import functools
import http.server
import json
import os
import shutil
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class Save(unittest.TestCase):
    def test_phone_gets_a_save_button_and_stays_in_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = os.path.join(tmp, "site")
            shutil.copytree(os.path.join(ROOT, "web"), site)
            os.mkdir(os.path.join(site, "book"))
            with open(os.path.join(site, "book", "book.json"), "w") as f:
                json.dump({"pdf": "Walking-with-Yeshua.pdf", "edition": "today", "pages": 4, "sheets": 1, "pdf_mb": 0.1}, f)
            with open(os.path.join(site, "book", "Walking-with-Yeshua.pdf"), "wb") as f:
                f.write(b"%PDF-1.4 test")
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=site))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch()
                    page = browser.new_page(user_agent="iPhone", viewport={"width": 390, "height": 780}, service_workers="block")
                    page.add_init_script("navigator.canShare = () => true; navigator.share = d => { window.shared = d.files[0].name; return Promise.resolve(); };")
                    page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                    page.click("#tabs >> text=Home")
                    self.assertIn("phone connection", page.inner_text("#bookGet"))
                    page.click("#bookGet >> text=Download the print copy")
                    page.click("#bookSave")
                    self.assertEqual(page.evaluate("window.shared"), "Walking-with-Yeshua.pdf")
                    self.assertTrue(page.url.split("#")[0].endswith("index.html"))
                    browser.close()
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
