"""📂 BibleChat files (web/paths.js): study paths and prayers made by a person or an AI agent. The example file
published with the format must pass, bad files must add nothing, and the description must be published."""
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging"))
import build_paths as bp  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def refs_of(d):
    for p in d["paths"]:
        for s in p["steps"]:
            yield from s["refs"]
        yield from p["closing_prayer"]["refs"]
    for p in d["prayers"]:
        yield from p["refs"]


JS = r"""
const P = require("./web/paths.js"), fs = require("fs");
const store = {};
const A = {books: async () => ["Genesis", "Psalms", "Matthew", "Philippians", "1 Peter"], bookName: b => b,
  chapter: async (k, b, c) => Array.from({length: 60}, (_, i) => [i + 1, "word " + b + " " + c + ":" + (i + 1)]),
  get: (k, d) => k in store ? JSON.parse(store[k]) : d, set: (k, v) => { store[k] = JSON.stringify(v); }, shareUrl: h => h};
(async () => {
  const good = fs.readFileSync("web/example.biblechat.json", "utf8");
  const ok = await P._file.read(A, "Here it is:\n```json\n" + good + "\n```");
  await P._file.add(ok); await P._file.add(await P._file.read(A, good));   // twice: replaced, not doubled
  const d = JSON.parse(good); d.paths[0].steps[0].refs = ["Matthew 6:25-99", "Nowhere 1:1"]; d.prayers[0].text = [];
  const bad = await P._file.read(A, JSON.stringify(d));
  let refused = false; try{ await P._file.add(bad); }catch(e){ refused = true; }
  const junk = await P._file.read(A, "hello");
  console.log(JSON.stringify({ok: ok.errors, bad: bad.errors, junk: junk.errors.length, refused,
    mine: JSON.parse(store["paths.mine"]), prayers: JSON.parse(store["prayers.mine"])}));
})();
"""


class StudyFileTest(unittest.TestCase):
    def test_example_references_exist_in_the_king_james(self):
        B = bp.Bibles(download=False)
        d = json.loads(read("web", "example.biblechat.json"))
        for ref in refs_of(d):
            self.assertTrue(B.verses(ref, "KJV"), ref)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_good_file_is_added_once_and_bad_file_adds_nothing(self):
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout)
        self.assertEqual(o["ok"], [])
        self.assertEqual(len(o["mine"]), 1)
        self.assertEqual(len(o["prayers"]), 2)
        self.assertTrue(o["refused"])
        self.assertEqual(o["junk"], 1)
        self.assertEqual(len(o["bad"]), 3, o["bad"])
        self.assertEqual(o["prayers"][-1]["paths"] or o["prayers"][0]["paths"], [o["mine"][0]["id"]])

    def test_description_is_published(self):
        for f in ("web/format.html", "web/example.biblechat.json"):
            self.assertIn(f, read(".github", "workflows", "pages.yml"))
            self.assertIn(os.path.basename(f), read("web", "sw.js"))
        self.assertIn("format.html", read("web", "llms.txt"))
        self.assertIn('A.shareUrl("format.html")', read("web", "paths.js"))


if __name__ == "__main__":
    unittest.main()
