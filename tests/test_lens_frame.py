"""📷 Bible Lens framing step (16 December 2026): after a photo is taken or picked, a gold box can be moved and resized around
just the column of text before it is read. Runs the real page in a browser (skipped if Playwright and Chrome are missing)."""
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_search_twice as base  # noqa: E402


def png(w=300, h=400):
    rows = b"".join(b"\x00" + b"".join(bytes([x * 255 // w, 140, y * 255 // h]) for x in range(w)) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


@unittest.skipUnless(base.sync_playwright and base.CHROME and os.path.exists(base.SRC), "Playwright, Chrome or the Yahweh Edition file is missing")
class LensFrameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base.SearchTwiceTest.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        base.SearchTwiceTest.tearDownClass.__func__(cls)

    def test_box_shows_moves_and_resizes(self):
        errors = []
        f = os.path.join(tempfile.mkdtemp(), "page.png")
        open(f, "wb").write(png())
        with base.sync_playwright() as p:
            b = p.chromium.launch(executable_path=base.CHROME, args=["--no-sandbox"])
            pg = b.new_page(viewport={"width": 390, "height": 780})
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.add_init_script("try{localStorage.setItem('bc:place', JSON.stringify({bible:%r, book:'Genesis', ch:1}))}catch(e){}" % self.bid)
            pg.goto("http://127.0.0.1:%d/" % self.port, wait_until="domcontentloaded")
            pg.wait_for_timeout(3000)
            pg.set_input_files("#lensLib", f)
            pg.wait_for_selector(".lens-box", timeout=10000)
            for need in ("[data-readbox]", "[data-readall]", "[data-again]"):
                self.assertTrue(pg.query_selector("#lensBody " + need), need)
            w0 = pg.evaluate("document.querySelector('.lens-box').getBoundingClientRect().width")
            hb = pg.query_selector(".lens-box i[data-h=r]").bounding_box()
            pg.mouse.move(hb["x"] + 15, hb["y"] + 15); pg.mouse.down(); pg.mouse.move(hb["x"] - 45, hb["y"] + 15, steps=5); pg.mouse.up()
            w1 = pg.evaluate("document.querySelector('.lens-box').getBoundingClientRect().width")
            self.assertLess(w1, w0 - 30, "dragging the right handle in did not make the box narrower")
            l0 = pg.evaluate("document.querySelector('.lens-box').getBoundingClientRect().left")
            bb = pg.query_selector(".lens-box").bounding_box()
            pg.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2); pg.mouse.down(); pg.mouse.move(bb["x"] + bb["width"] / 2 + 30, bb["y"] + bb["height"] / 2, steps=5); pg.mouse.up()
            l1 = pg.evaluate("document.querySelector('.lens-box').getBoundingClientRect().left")
            self.assertGreater(l1, l0 + 10, "dragging the box did not move it")
            pg.screenshot(path=os.path.join(os.environ.get("TMPDIR", "/tmp"), "lens_frame.png"))
            pg.click("[data-readbox]"); pg.wait_for_timeout(1500)
            self.assertFalse(pg.query_selector(".lens-box"), "the frame stays after pressing Read")
            b.close()
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
