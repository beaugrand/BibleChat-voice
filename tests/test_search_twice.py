"""🔍 Search: a second search must never leave a blank screen (Hans found it on his phone, 8 December 2026).

Runs the real phone page in a browser (Playwright with Chrome or Chromium; skipped if they are not installed) with one
small Bible built from the repository's own Yahweh Edition file, then searches three times in a row: words, other words,
words that match nothing. Each must say "Searching…" at once and end with an answer on screen, never an empty area.
"""
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover
    sync_playwright = None
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
SRC = os.path.join(ROOT, "bibles", "eng-yahweh-edition.usfx.xml")


@unittest.skipUnless(sync_playwright and CHROME and os.path.exists(SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class SearchTwiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        for f in os.listdir(os.path.join(ROOT, "web")):
            p = os.path.join(ROOT, "web", f)
            if os.path.isfile(p) and f.endswith((".html", ".js", ".json", ".webmanifest", ".svg", ".png", ".jpg")):
                shutil.copy(p, cls.tmp)
        shutil.copytree(os.path.join(ROOT, "web", "paths"), os.path.join(cls.tmp, "paths"))
        code = ("import sys,runpy; sys.path.insert(0, %r); sys.path.insert(0, %r)\n"
                "from bibleask import catalog\n"
                "es = [e for e in catalog.entries() if e['file'] == 'eng-yahweh-edition.usfx.xml']\n"
                "catalog.entries = lambda: es\n"
                "sys.argv = ['build_data.py', %r, '--src', %r]\n"
                "runpy.run_path(%r, run_name='__main__')\n") % (ROOT, os.path.join(ROOT, "web"), cls.tmp, os.path.join(ROOT, "bibles"), os.path.join(ROOT, "web", "build_data.py"))
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, timeout=300)
        # the page opens the King James by default: point it at the one Bible built here
        cls.bid = json.load(open(os.path.join(cls.tmp, "data", "catalog.json"), encoding="utf-8"))["bibles"][0]["id"]
        handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=cls.tmp, **k)  # noqa: E731
        cls.httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close(); shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_three_searches_in_a_row(self):
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.click("text=Search >> nth=-1"); pg.wait_for_selector("#q", state="visible", timeout=15000)
            text = lambda: pg.evaluate("document.querySelector('#results').innerText.trim()")  # noqa: E731
            for words in ("peace", "love your enemies", "zzzzqx"):
                pg.fill("#q", words); pg.click("#sform button")
                pg.wait_for_timeout(250)
                self.assertTrue(text(), "blank screen right after pressing Find for %r" % words)
                pg.wait_for_function("document.querySelector('#results').innerText.trim() && !/^Searching/.test(document.querySelector('#results').innerText.trim())", timeout=30000)
                self.assertTrue(text(), "blank screen after searching %r" % words)
            self.assertIn("Nothing found", text())
            b.close()


if __name__ == "__main__":
    unittest.main()
