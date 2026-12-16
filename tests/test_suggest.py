"""🔎 Typing suggestions (web/suggest.js): type "j" and the words that start with j show under the field.

Used by Search, Study Paths and Prayers. The word matching is tested with Node.js (skipped if it is not installed); the
hooks into the three pages are checked in the code.
"""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class SuggestWiringTest(unittest.TestCase):
    def test_the_three_pages_use_it_and_it_ships(self):
        self.assertIn('<script src="suggest.js"></script>', read("web", "index.html"))
        self.assertIn("BCSuggest.attach($(\"#q\")", read("web", "index.html"))        # Search
        self.assertIn("BCSuggest.attach(inp", read("web", "paths.js"))                 # Study Paths
        self.assertIn("BCSuggest.attach(inp", read("web", "prayers.js"))               # Prayers
        self.assertIn('"suggest.js"', read("web", "build_study.py"))                   # copied into the phone site
        self.assertIn('"suggest.js"', read("web", "sw.js"))                            # kept for offline use


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class SuggestWordsTest(unittest.TestCase):
    def run_js(self, body):
        script = "global.document={head:{appendChild(){}},createElement(){return {}}};const S=require(%s);%s" % (json.dumps(os.path.join(ROOT, "web", "suggest.js")), body)
        return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)

    def test_words_finish_the_last_word_most_used_first(self):
        out = self.run_js("""const v=S.vocab(["Jesus said to Jacob","Jesus and Joseph","Jesus went to the Jordan","just joy"]);
          console.log(JSON.stringify({j:S.words(v,"j").map(x=>x.value), tail:S.words(v,"love Je").map(x=>x.value), none:S.words(v,"zzz"), exact:S.words(v,"jesus").map(x=>x.value)}))""")
        self.assertEqual(out["j"][0], "Jesus")                # three times: first
        self.assertEqual(set(out["j"]), {"Jesus", "Jacob", "Joseph", "Jordan", "joy", "just"})
        self.assertEqual(out["tail"], ["love Jesus"])         # only the last word is finished
        self.assertEqual(out["none"], [])
        self.assertEqual(out["exact"], [])                    # a word already typed in full is not offered again

    def test_names_keep_their_capital_letter(self):
        out = self.run_js("""const v=S.vocab(["Jesus wept","then Jesus spoke","a joy and joy"]);
          console.log(JSON.stringify(S.words(v,"j").map(x=>x.label)))""")
        self.assertEqual(out, ["Jesus", "joy"])


if __name__ == "__main__":
    unittest.main()
