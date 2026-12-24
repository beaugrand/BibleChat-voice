import os, tempfile, unittest
from unittest import mock

from bibleask import phoneapp

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


class PhoneAppInComputerApp(unittest.TestCase):
    def test_own_files_with_the_way_back(self):
        body, ctype = phoneapp.get("", WEB)
        self.assertIn(b"Computer chat", body)
        self.assertIn(b"/api/ping", body)
        self.assertTrue(ctype.startswith("text/html"))
        self.assertIn("javascript", phoneapp.get("sw.js", WEB)[1])

    def test_nothing_outside_the_folder(self):
        for bad in ("../README.md", "data/../../x", "/etc/passwd", "build_data.py", "data\\x", ".gitignore"):
            self.assertIsNone(phoneapp.get(bad, WEB), bad)

    def test_bibles_are_fetched_once_and_kept(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(phoneapp, "_cache_dir", lambda: tmp):
            with mock.patch.object(phoneapp, "_download", lambda url: b'{"ok":1}'):
                self.assertEqual(phoneapp.get("data/kjv.json", WEB)[0], b'{"ok":1}')
            def offline(url):
                raise OSError("no internet")
            with mock.patch.object(phoneapp, "_download", offline):
                self.assertEqual(phoneapp.get("data/kjv.json", WEB)[0], b'{"ok":1}')
                self.assertIsNone(phoneapp.get("data/web.json", WEB))


if __name__ == "__main__":
    unittest.main()
