"""📕 The printed book holds every study path and prayer (except the Friday night studies) and prints in the right order."""
import io
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from xml.dom import minidom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging"))
import build_book  # noqa: E402

try:
    import pypdf
except ImportError:
    pypdf = None


def web(*p):
    with open(os.path.join(ROOT, "web", *p), encoding="utf-8") as f:
        return json.load(f)


class Book(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.T = build_book.Text()
        cls.parts = dict(build_book.sections(cls.T, {}, "today"))

    def test_every_study_path_and_step_is_in_it(self):
        for item in web("paths", "index.json"):
            if item.get("category") == build_book.LEFT_OUT:
                self.assertNotIn(item["id"], self.parts)
                continue
            self.assertIn(item["id"], self.parts)
            for i, step in enumerate(web("paths", item["id"] + ".json")["steps"], 1):
                page = self.parts[f"{item['id']}--{i}"]
                self.assertIn(build_book.esc(step["question"]), page)

    def test_every_prayer_is_in_it(self):
        everything = "".join(self.parts.values())
        for pr in build_book.load()[2]:
            self.assertIn(build_book.esc(pr["title"]), everything, pr["id"])

    def test_words_of_yeshua_are_red(self):
        self.assertIn('class="red"', self.T.passage("Matthew 28:19"))

    def test_epub_pages_are_well_formed(self):
        with tempfile.TemporaryDirectory() as out:
            build_book.write_epub(self.T, out, "today")
            with zipfile.ZipFile(os.path.join(out, build_book.NAME + ".epub")) as z:
                for name in z.namelist():
                    if name.endswith((".xhtml", ".opf", ".xml")):
                        minidom.parseString(z.read(name))

    @unittest.skipIf(pypdf is None, "pypdf is not installed")
    def test_two_pages_a_side_cut_and_stack(self):
        from pypdf.generic import DecodedStreamObject, NameObject
        w = pypdf.PdfWriter()
        for i in range(1, 9):     # eight half-letter pages, each remembering its number
            page = w.add_blank_page(width=396, height=612)
            data = DecodedStreamObject()
            data.set_data(f"BT (page{i}) Tj ET".encode())
            page[NameObject("/Contents")] = w._add_object(data)
        with tempfile.TemporaryDirectory() as out:
            src = os.path.join(out, "in.pdf")
            with open(src, "wb") as f:
                w.write(f)
            self.assertEqual(build_book.impose(src, out), 2)
            done = pypdf.PdfReader(os.path.join(out, build_book.NAME + ".pdf"))
            self.assertEqual(len(done.pages), 4)     # front and back of two sheets
            # sheet by sheet: front (left, right), back (left, right); the back halves change places for a short-edge flip
            found = []
            for p in done.pages:
                found.append(tuple(int(n) for n in re.findall(rb"\(page(\d)\)", p.get_contents().get_data())))
            self.assertEqual(found, [(1, 5), (6, 2), (3, 7), (8, 4)])
            self.assertNotIn(b"-1.0 ", done.pages[1].get_contents().get_data())     # nothing turned upside down
            self.assertEqual({(float(p.mediabox.width), float(p.mediabox.height)) for p in done.pages}, {(792.0, 612.0)})


if __name__ == "__main__":
    unittest.main()
