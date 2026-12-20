"""📜 Study Paths: the rules of "only the truth" (packaging/build_paths.py, web/paths.js).

Every reference exists in its Bible, every quiz answer is a verse of its path, no question or step without a
verse, quoted words really stand in the verses, commentary never shows without its label, the published files
in web/paths/ match their hand-written sources, and both versions of BibleChat carry the feature.
"""
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "packaging"))

import build_paths as bp  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


SOURCES = sorted(glob.glob(os.path.join(bp.SRC_DIR, "*.json")))
_BIBLES = None


def bibles():
    """KJV (built in, or the downloaded copy if the build left one), the Ethiopian Canon, and the BSB if present."""
    global _BIBLES
    if _BIBLES is None:
        _BIBLES = bp.Bibles(download=False)
    return _BIBLES


def need_full_texts(test):
    """The quotation rules compare against the downloaded KJV and BSB (packaging/build_paths.py fetches them; the
    phone build runs it with --check). Without those files, e.g. offline or in the computer build, skip instead of
    failing on wording that only the full texts carry."""
    import tempfile
    have = all(os.path.exists(os.path.join(tempfile.gettempdir(), f)) for f in bp.FILES.values())
    if not have:
        test.skipTest("KJV/BSB downloads not present; run python packaging/build_paths.py --check")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# the Friday night Bible study: one study for each of the 12 chapters of Daniel
DANIEL_FRIDAY = ["daniel-1-purposed-in-his-heart", "daniel-2-statue-and-stone", "daniel-3-fiery-furnace", "daniel-4-the-tree-and-the-king",
                 "daniel-5-writing-on-the-wall", "daniel-6-the-den-and-the-window", "daniel-7-four-beasts-and-the-son-of-man",
                 "daniel-8-the-ram-the-goat-and-the-horn", "daniel-9-the-prayer-and-the-seventy-weeks", "daniel-10-the-man-in-linen",
                 "daniel-11-kings-of-the-north-and-south", "daniel-12-the-end-and-the-rising"]


class PathRulesTest(unittest.TestCase):
    def test_every_path_passes_every_rule(self):
        self.assertGreaterEqual(len(SOURCES), 6)
        need_full_texts(self)
        B = bibles()
        for f in SOURCES:
            with self.subTest(path=os.path.basename(f)):
                p = load(f)
                bp.check_path(p, B, os.path.basename(f)[:-5])   # raises PathError on any broken rule
                for s in p["steps"]:
                    self.assertTrue(s["question"].strip() and s["refs"])
                for q in p["quiz"]:
                    self.assertTrue(q["q"].strip() and q.get("answer_refs"), q)
        bp.check_quoted(B)

    def test_broken_paths_are_refused(self):
        need_full_texts(self)
        B = bibles()
        good = load(os.path.join(bp.SRC_DIR, "light-before-sun.json"))
        def broken(change):
            p = copy.deepcopy(good); change(p)
            with self.assertRaises(bp.PathError):
                bp.check_path(p, B, "light-before-sun")
        broken(lambda p: p["steps"][0].update(refs=["Genesis 1:99"]))                     # no such verse
        broken(lambda p: p["steps"][0].update(refs=[]))                                    # a step without a verse
        broken(lambda p: p["quiz"][0].update(answer_refs=["Romans 8:28"]))                 # answer outside the path
        broken(lambda p: p["quiz"][0].update(answer_refs=[]))                              # a question without a verse
        broken(lambda p: p["quiz"][2].update(word="sunshine"))                             # fill-in word not in the verse
        broken(lambda p: p["quiz"][1].update(check={"bible": "KJV", "word": "Sunday"}))    # multiple choice not proved by the verse
        broken(lambda p: p["steps"][0].update(notes=["my-own-notes"]))                     # unlabelled commentary
        broken(lambda p: p["quiz"][4].update(q='Which verse says "the sun shall rule for ever"?'))   # a made-up quotation
        broken(lambda p: p["required_refs"].append("John 3:16"))                           # a listed verse no step shows
        broken(lambda p: p.update(quiz=p["quiz"][:8]))                                     # bank no bigger than what is shown
        ok = copy.deepcopy(good); bp.check_path(ok, B, "light-before-sun")

    def test_published_paths_match_their_sources(self):
        index = load(os.path.join(bp.OUT_DIR, "index.json"))
        self.assertEqual(sorted(x["id"] for x in index), sorted(os.path.basename(f)[:-5] for f in SOURCES))
        for f in SOURCES:
            built = load(os.path.join(bp.OUT_DIR, os.path.basename(f)))
            self.assertEqual(built["built_from"]["sha"], bp.sha(f), f"run python packaging/build_paths.py ({os.path.basename(f)})")
            self.assertEqual(built["built_from"]["checked_in"], ["KJV", "ETH", "BSB"])   # checked against all three
            self.assertEqual(built["labels"], bp.NOTES)
            for q in built["quiz"]:
                self.assertIn("why", q); self.assertIn("score", q)
                self.assertTrue(all(isinstance(w, str) and w for w in q["why"]))

    def test_paths_hold_references_not_scripture(self):
        # a path file holds references and questions; whole verses never sit in it
        B = bibles()
        kjv = {bp.norm(t) for t in B.text["KJV"].values() if len(t) > 60}
        for f in SOURCES:
            s = bp.norm(read("packaging", "paths", os.path.basename(f)))
            self.assertFalse([t for t in kjv if t in s], f)

    def test_first_paths_cover_hans_list(self):
        names = {os.path.basename(f)[:-5] for f in SOURCES}
        for pid in ("light-before-sun", "mist-not-rain", "the-name", "heavens-and-earth", "enoch-and-the-watchers", "word-made-flesh"):
            self.assertIn(pid, names)
        p = load(os.path.join(bp.SRC_DIR, "the-name.json"))
        facts = [f for s in p["steps"] for f in s.get("facts", [])]
        self.assertTrue(any("H3091" in f.get("strongs", []) for f in facts) and any("G2424" in f.get("strongs", []) for f in facts))
        self.assertTrue(any(s["look_closer"].get("letters") == "H3068" for s in p["steps"]))   # YHWH letter by letter


    def test_forgiveness_path(self):
        """The first of the six common topics (handover, 14 November 2026): Forgiveness, in Foundations, not a group path."""
        f = load(os.path.join(bp.SRC_DIR, "forgiveness.json"))
        self.assertEqual(f["category"], "Foundations"); self.assertNotIn("group", f); self.assertTrue(f["red_letters"])
        self.assertTrue(f["opening_question"].startswith("How many times must we forgive, and what does being forgiven ask of us?"))
        for r in ("Matthew 18:21-22", "Matthew 18:23-35", "Matthew 6:12-15", "Psalms 103:8-12", "Luke 15:11-24", "Luke 23:33-34",
                  "Ephesians 4:31-32", "1 John 1:8-10"):
            self.assertIn(r, f["required_refs"])
        self.assertTrue(all(s.get("apply") for s in f["steps"]))                   # a "For me" question on every step
        text = json.dumps(f)
        self.assertNotIn("Jesus", text)   # Yeshua in our own words; verse text is never in the file
        self.assertTrue(os.path.exists(os.path.join(ROOT, "web", "paths", "img", "forgiveness.jpg")))

    def test_watch_and_be_ready_path(self):
        """Matthew 24 and 25 read whole (20 December 2026), in Prophecy: every verse of both chapters is in a step, and
        every step has facts and a "For me" line, so guided study by voice can read, ask, reflect and apply."""
        f = load(os.path.join(bp.SRC_DIR, "watch-and-be-ready.json"))
        self.assertEqual(f["category"], "Prophecy"); self.assertNotIn("group", f); self.assertTrue(f["red_letters"])
        for r in ("Matthew 24:1-51", "Matthew 25:1-46"):
            self.assertIn(r, f["required_refs"])
        self.assertTrue(all(s.get("apply") and s.get("facts") for s in f["steps"]))
        self.assertNotIn("Jesus", json.dumps(f))   # Yeshua in our own words; verse text is never in the file
        self.assertTrue(os.path.exists(os.path.join(ROOT, "web", "paths", "img", "watch-and-be-ready.jpg")))

    def test_faith_path(self):
        """The second common topic: Faith, with Ephesians 2:8-9 and James 2:14-26 on the screen together."""
        f = load(os.path.join(bp.SRC_DIR, "faith.json"))
        self.assertEqual(f["category"], "Foundations"); self.assertNotIn("group", f)
        self.assertTrue(f["opening_question"].startswith("What is faith, and how does it grow?"))
        for r in ("Hebrews 11:1-3", "Hebrews 11:4-6", "Romans 10:17", "Habakkuk 2:2-4", "Matthew 17:19-20", "Ephesians 2:8-10", "James 2:14-26"):
            self.assertIn(r, f["required_refs"])
        both = [s for s in f["steps"] if "Ephesians 2:8-10" in s["refs"]]
        self.assertEqual(len(both), 1); self.assertIn("James 2:14-26", both[0]["refs"]); self.assertTrue(both[0]["side_by_side"])
        self.assertIn("no verdict", json.dumps(both[0]["facts"]))
        self.assertTrue(all(s.get("apply") for s in f["steps"]))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "web", "paths", "img", "faith.jpg")))

    def test_baptism_path(self):
        """The third common topic: Baptism. Each Christian reading is shown with its own verses, no verdict."""
        f = load(os.path.join(bp.SRC_DIR, "baptism.json"))
        self.assertEqual(f["category"], "Foundations"); self.assertNotIn("group", f)
        self.assertTrue(f["opening_question"].startswith("What does the Bible say baptism is, and who is it for?"))
        for r in ("Matthew 3:13-17", "Matthew 28:18-20", "Mark 16:15-16", "Acts 2:37-41", "Acts 8:35-39", "Romans 6:3-5",
                  "Colossians 2:11-12", "1 Peter 3:20-21", "Galatians 3:26-29"):
            self.assertIn(r, f["required_refs"])
        verdicts = [x for s in f["steps"] for x in s["facts"] if "no verdict" in x["text"]]
        self.assertGreaterEqual(len(verdicts), 4)   # saved by it or a sign; who; how; in what words
        self.assertTrue(all(s.get("apply") for s in f["steps"]))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "web", "paths", "img", "baptism.jpg")))

    def test_ten_commandments_path(self):
        """The fourth common topic: Exodus 20 beside Deuteronomy 5, the numberings shown, the Sabbath study pointed to."""
        f = load(os.path.join(bp.SRC_DIR, "the-ten-commandments.json"))
        self.assertEqual(f["category"], "Foundations"); self.assertNotIn("group", f)
        self.assertTrue(f["opening_question"].startswith("What did God say at Sinai, and what did Yeshua say about it?"))
        for r in ("Exodus 20:1-2", "Exodus 20:3-6", "Exodus 20:8-11", "Exodus 20:17", "Matthew 5:17-19", "Matthew 22:36-40",
                  "Romans 13:8-10", "James 2:10-12"):
            self.assertIn(r, f["required_refs"])
        sab = [s for s in f["steps"] if "Exodus 20:8-11" in s["refs"]][0]
        self.assertTrue(sab["side_by_side"]); self.assertIn("Deuteronomy 5:12-15", sab["refs"])
        self.assertIn("The Sabbath: God's day of rest", json.dumps(sab["facts"]))      # points to the 3-part study
        self.assertIn("Jewish tradition", json.dumps(f["steps"][1]["facts"]))           # the ways of numbering
        self.assertTrue(all(s.get("apply") for s in f["steps"]))
        self.assertTrue(os.path.exists(os.path.join(ROOT, "web", "paths", "img", "the-ten-commandments.jpg")))

    def test_hans_new_paths_and_pictures(self):
        names = {os.path.basename(f)[:-5] for f in SOURCES}
        self.assertIn("husband-and-wife", names); self.assertIn("the-rainbow", names)
        self.assertIn("freedom-from-bondage", names)
        self.assertIn("my-body-a-temple", names); self.assertIn("life-in-the-womb", names)
        m1 = load(os.path.join(bp.SRC_DIR, "mirror-1-four-beasts.json"))
        self.assertEqual(m1["series"]["id"], "mirror-prophecies"); self.assertEqual(m1["series"]["session"], 1)
        sessions = sorted(load(f)["series"]["session"] for f in SOURCES if load(f).get("series", {}).get("id") == "mirror-prophecies")
        self.assertEqual(sessions, [1, 2, 3, 4, 5, 6, 7])                         # all seven sessions of the series
        self.assertIn("Revelation 13:1-2", m1["required_refs"]); self.assertIn("Daniel 7:1-8", m1["required_refs"])
        for f in SOURCES:                                                            # every picture moves (or says why not)
            self.assertIn(load(f).get("anim", {}).get("kind"), bp.ANIMS, os.path.basename(f))
        d2 = load(os.path.join(bp.SRC_DIR, "daniel-2-statue-and-stone.json"))
        self.assertEqual(d2["category"], bp.GROUPS); self.assertTrue(d2["group"])
        self.assertTrue(d2["read_along"]["url"].startswith("https://"))           # TS2009: a link, never its text
        i53 = load(os.path.join(bp.SRC_DIR, "isaiah-53-suffering-servant.json"))   # Isaiah 52:13-53:12 with its fulfilment
        for r in ("Isaiah 52:13-15", "Isaiah 53:1-12", "Acts 8:27-35", "1 Peter 2:21-25", "Luke 22:37", "Matthew 8:16-17"):
            self.assertIn(r, i53["required_refs"])
        self.assertEqual(i53["category"], "Prophecy"); self.assertTrue(i53["read_along"]["url"].startswith("https://"))
        gs = load(os.path.join(bp.SRC_DIR, "garden-serpent-and-cain.json"))   # the serpent, Eve, Cain and Abel, tested by the text
        for r in ("Genesis 3:1-6", "Genesis 3:14-15", "Genesis 4:1-2", "Genesis 4:3-8", "Genesis 38:2-5", "Romans 9:10-12", "1 John 3:8-12", "John 8:37-44"):
            self.assertIn(r, gs["required_refs"])
        wt = load(os.path.join(bp.SRC_DIR, "wheat-and-tares.json"))           # who is gathered first, and the falling away
        for r in ("Matthew 13:24-30", "Matthew 13:36-43", "Matthew 24:36-42", "John 14:3", "2 Thessalonians 2:3-12", "Matthew 24:23-27"):
            self.assertIn(r, wt["required_refs"])
        self.assertEqual(gs["category"], "Creation"); self.assertEqual(wt["category"], "Prophecy")
        fb = load(os.path.join(bp.SRC_DIR, "freedom-from-bondage.json"))
        for r in ("John 8:34", "John 8:36", "Psalms 107:13-14", "Romans 6:14", "1 Corinthians 10:13", "Galatians 5:1", "1 John 1:9"):
            self.assertIn(r, fb["required_refs"])
        hw = load(os.path.join(bp.SRC_DIR, "husband-and-wife.json"))
        for r in ("Genesis 2:18-25", "Proverbs 31:10-31", "Song of Solomon 2:1-16", "Ephesians 5:21-33", "Colossians 3:18-19",
                  "1 Corinthians 7:1-16", "1 Corinthians 13:4-8", "1 Peter 3:1-7", "Hebrews 13:4", "Ecclesiastes 4:9-12", "Mark 10:6-9"):
            self.assertIn(r, hw["required_refs"])
        rb = load(os.path.join(bp.SRC_DIR, "the-rainbow.json"))
        for r in ("Genesis 9:8-17", "Ezekiel 1:26-28", "Revelation 4:2-3", "Revelation 10:1", "Isaiah 54:9-10"):
            self.assertIn(r, rb["required_refs"])
        # every path has a category (the filter chips) and its own picture, and the cards get them from index.json
        index = {x["id"]: x for x in load(os.path.join(bp.OUT_DIR, "index.json"))}
        for f in SOURCES:
            pid = os.path.basename(f)[:-5]
            self.assertTrue(load(f).get("category"), pid)
            img = os.path.join(bp.IMG_DIR, pid + ".jpg")
            self.assertTrue(os.path.exists(img), pid)
            with open(img, "rb") as fh:
                self.assertEqual(fh.read(3), b"\xff\xd8\xff")                     # a real JPEG
            self.assertLess(os.path.getsize(img), 150_000)                            # small enough for a phone
            x = index[pid]
            self.assertEqual(x["image"], "img/" + pid + ".jpg")
            self.assertEqual(len(x["step_questions"]), x["steps"])
            self.assertGreaterEqual(x["minutes"], 10)


class PathPagesTest(unittest.TestCase):
    def test_reflect_replaces_the_quiz_at_the_end(self):
        # 🕊 Reflect: remember points (checked against the Bibles by the build), two minutes of silence, then the closing prayer
        js = read("web", "paths.js")
        for part in ("async function showReflect(", 'pv-toquiz">🕊 Reflect ›', "STILL_SECS = 120", "function stillToggle(", "function stillDone(",
                     "navigator.wakeLock", "reflected: new Date()", 'data-ls="reflect"', "Questions and answers (optional)", "stillStop();",
                     "BCPrayers.closing(root.querySelector(\"#pvPrayer\"), p);   // 🙏 the closing prayer"):
            self.assertIn(part, js)
        self.assertIn("finished: !!(g.score || g.reflected)", js)
        for f in SOURCES:
            rem = load(f).get("remember") or []
            self.assertTrue(2 <= len(rem) <= 8, os.path.basename(f))
            self.assertTrue(all(pt["text"].strip() and pt["refs"] for pt in rem), os.path.basename(f))
        B = bibles(); need_full_texts(self)
        good = load(os.path.join(bp.SRC_DIR, "light-before-sun.json"))
        p = copy.deepcopy(good); p["remember"][0]["refs"] = ["Romans 8:28"]          # a reminder outside the path is refused
        with self.assertRaises(bp.PathError): bp.check_path(p, B, "light-before-sun")
        p = copy.deepcopy(good); p["remember"][1]["text"] = '"God is darkness"'       # a made-up quotation is refused
        with self.assertRaises(bp.PathError): bp.check_path(p, B, "light-before-sun")

    def test_daniel_has_a_friday_study_for_every_chapter(self):
        idx = {x["id"]: x for x in load(os.path.join(bp.OUT_DIR, "index.json"))}
        for n, pid in enumerate(DANIEL_FRIDAY, 1):
            self.assertIn(pid, idx, f"Daniel {n}")
            self.assertTrue(idx[pid]["title"].startswith(f"Daniel {n}:"), pid)
            self.assertEqual(idx[pid]["group"], "Friday night Bible study")
            self.assertEqual(idx[pid]["category"], "Bible Study Groups")
            self.assertTrue(os.path.exists(os.path.join(bp.IMG_DIR, pid + ".jpg")), pid)
            # Hans, 19 December: no dates. The group cannot know how many chapters it finishes in a night.
            self.assertNotIn("study_date", idx[pid], pid)

    def test_enduring_until_he_comes(self):
        """The study path on enduring: deception, persecution, the mark, "come out of her", and God's provision."""
        idx = {x["id"]: x for x in load(os.path.join(bp.OUT_DIR, "index.json"))}
        self.assertEqual(idx["enduring-until-he-comes"]["category"], "Prophecy")
        p = load(os.path.join(bp.OUT_DIR, "enduring-until-he-comes.json"))
        refs = [r for s in p["steps"] for r in s["refs"]]
        for r in ("Matthew 24:9-14", "Matthew 24:4-5", "Revelation 13:11-18", "Revelation 18:1-8",
                  "1 Kings 17:1-16", "Exodus 16:14-21", "Psalms 91:1-16"):
            self.assertIn(r, refs)
        # where readers differ, the path shows each reading and gives no verdict
        facts = " ".join(f["text"] for s in p["steps"] for f in s["facts"])
        self.assertGreaterEqual(facts.count("differ"), 7)
        self.assertIn("Outside the Bible, not Scripture", facts)
        ids = {x["id"] for x in json.loads(read("web", "prayers.json"))["prayers"]}
        self.assertIn("path-enduring-until-he-comes", ids)
        for lang in ("es", "de"):
            self.assertIn("path-enduring-until-he-comes", json.loads(read("web", f"prayers.{lang}.json"))["prayers"])

    def test_undated_group_studies_run_in_chapter_order(self):
        js = read("web", "paths.js")
        self.assertIn("localeCompare(String(b.title), undefined, {numeric: true})", js[js.index("function groupOrder("):js.index("function groupOrder(") + 700])

    def test_bible_study_group_is_one_folder(self):
        # a Bible study group's studies (official and the ones readers make) are one folder, the next study first
        js = read("web", "paths.js")
        for part in ("function folderOf(", "function groupOrder(", 'kind: "group"', "#/paths/group/", "showFolder(\"group\", slug(S.path.group))",
                     'data-f="group"', 'data-f="study_date"', "g: p.group || undefined", "· \" + esc(T(\"next\"))"):
            self.assertIn(part, js)
        friday = [x for x in load(os.path.join(bp.OUT_DIR, "index.json")) if x.get("group") == "Friday night Bible study"]
        self.assertEqual(sorted(x["id"] for x in friday), sorted(DANIEL_FRIDAY))                 # all twelve chapters of Daniel
        self.assertTrue(all(x["read_along"]["label"] == "TS2009" for x in friday))
        import tempfile
        sys.path.insert(0, os.path.join(ROOT, "web")); import build_share
        with tempfile.TemporaryDirectory() as out:                              # the group's own share page
            build_share.write_share_pages(out)
            with open(os.path.join(out, "group", "friday-night-bible-study", "index.html"), encoding="utf-8") as fh:
                pg = fh.read()
            self.assertIn("Friday night Bible study", pg); self.assertIn("#/paths/group/friday-night-bible-study", pg)
        self.assertIn('"group/" + g[1] + "/"', js)
        d3 = load(os.path.join(bp.SRC_DIR, "daniel-3-fiery-furnace.json"))
        self.assertIn("Daniel 3:16-18", d3["required_refs"]); self.assertIn("Daniel 3:19-25", d3["required_refs"])

    def test_series_is_one_folder(self):
        # a series (the 7 sessions of Revelation & Daniel) is one folder card on the main page; its sessions are inside
        js = read("web", "paths.js")
        for part in ("function folderCard(", "pv-folder", "pv-sopen", "async function showSeries(", 'S.view = "series"',
                     "if(all[2]) await showFolder(all[1], all[2])", "S.path && S.path.series) showSeries(S.path.series.id)", "folders first"):
            self.assertIn(part, js)
        series = {}
        for x in load(os.path.join(bp.OUT_DIR, "index.json")):
            if x.get("series"):
                series.setdefault(x["series"]["id"], []).append(x["series"]["session"])
        self.assertEqual(sorted(series["mirror-prophecies"]), list(range(1, 8)))

    def test_quran_and_the_bible_series(self):
        # "What does the Quran say about the Bible?": 8 sessions in Other Faiths; the Quran's words in their own box,
        # labelled "not Scripture", in Sale (1734) and Pickthall (1930) side by side; every answer still a Bible verse
        sys.path.insert(0, os.path.join(ROOT, "packaging")); import build_outside as bo
        lib = bo.load_library()["Quran"]
        self.assertIn("not Scripture", lib["label"])
        self.assertEqual([t["name"] for t in lib["translations"]], ["George Sale (1734)", "Marmaduke Pickthall (1930)"])
        for r in ("3:3-4", "5:47", "10:94", "4:157-158", "112:1-4", "29:46"):
            self.assertIn(r, lib["passages"])
        self.assertIn("One God", lib["passages"]["4:171"]["pickthall"])         # the 1930 printing, not Tanzil's "One Allah"
        self.assertIn("barter not", lib["passages"]["5:44"]["pickthall"])
        mine = sorted((load(f) for f in SOURCES if load(f).get("series", {}).get("id") == "quran-and-the-bible"), key=lambda p: p["series"]["session"])
        self.assertEqual([p["series"]["session"] for p in mine], list(range(1, 9)))
        boxes = 0
        for p in mine:
            self.assertEqual(p["category"], "Other Faiths"); self.assertEqual(len(p["quiz"]), 18)
            built = load(os.path.join(bp.OUT_DIR, p["id"] + ".json"))
            self.assertEqual([o["name"] for o in built["outside_sources"]], ["George Sale (1734)", "Marmaduke Pickthall (1930)"])
            for s in built["steps"]:
                for b in s.get("outside", []):
                    boxes += 1
                    self.assertTrue(b["ref"].startswith("Quran ")); self.assertIn("not Scripture", b["label"])
                    self.assertEqual(len(b["texts"]), 2); self.assertTrue(all(t["text"] for t in b["texts"]))
            for q in built["quiz"]:                                                # answers are Bible verses only
                self.assertTrue(all(not r.startswith("Quran") for r in q["answer_refs"]))
        self.assertGreaterEqual(boxes, 20)
        for r in ("Isaiah 8:20", "Galatians 1:8"): self.assertIn(r, mine[1]["required_refs"])
        for r in ("Psalms 2:7", "Matthew 16:16", "John 1:14", "Deuteronomy 6:4"): self.assertIn(r, mine[5]["required_refs"])
        js = read("web", "paths.js")
        for part in ("function outsideBoxes(", 'class="pv-outside"', "pv-ocols", "📖 The Bible", 'T("Not Scripture.")', "outside_sources", '"Other Faiths"'):
            self.assertIn(part, js)

    def test_outside_words_are_refused_when_wrong(self):
        need_full_texts(self)
        B = bibles()
        good = load(os.path.join(bp.SRC_DIR, "quran-3-judge-by-the-gospel.json"))
        def broken(change):
            p = copy.deepcopy(good); change(p)
            with self.assertRaises(bp.PathError):
                bp.check_path(p, B, "quran-3-judge-by-the-gospel")
        broken(lambda p: p["steps"][0].update(outside=["Quran 5:999"]))                   # a passage nobody checked
        broken(lambda p: p["steps"][0].update(question='The Quran says "the Gospel was lost". What does John say?'))   # a made-up quote
        broken(lambda p: p["quiz"][0].update(answer_refs=["Quran 5:47"]))                  # the answer must be a Bible verse
        bp.check_path(copy.deepcopy(good), B, "quran-3-judge-by-the-gospel")
        import tempfile
        sys.path.insert(0, os.path.join(ROOT, "packaging")); import build_outside as bo
        tmp = tempfile.gettempdir()
        if all(os.path.exists(os.path.join(tmp, n)) for n in bo.FILES):              # the word-for-word check against the sources
            lib, texts = bo.load_library(), bo.fetch(tmp)
            self.assertGreaterEqual(bo.check(lib, texts), 30)
            bad = copy.deepcopy(lib); bad["Quran"]["passages"]["5:47"]["sale"] += " and the gospel was lost"
            with self.assertRaises(bo.OutsideError): bo.check(bad, texts)
            bad = copy.deepcopy(lib); bad["Quran"]["passages"]["4:171"]["pickthall"] = bad["Quran"]["passages"]["4:171"]["pickthall"].replace("a messenger", "a prophet")
            with self.assertRaises(bo.OutsideError): bo.check(bad, texts)

    def test_listen_on_every_study_path_screen(self):
        js = read("web", "paths.js")
        for part in ('data-ls="step"', 'data-ls="quiz"', "🔊 Listen to this step", "🔊 Listen to the questions", "lsSegments", "lsStart", "lsPause",
                     "lsSkip", "lsStop", "pv-player", "pv-saying", "speechSynthesis", "A.speak", "A.voice", "A.onListen", 'data-key="${esc(key || "")}"',
                     "S.lsAuto", "if(LS.on && !LS.moving) lsStop();", "function close(){ lsStop();"):
            self.assertIn(part, js)
        self.assertIn("details.pv-notesec[open] .pnote", js)                     # commentary is read only when open, with its label
        phone, computer = read("web", "index.html"), read("bibleask", "web", "index.html")
        for part in ("voice: kind =>", "onListen: () => { sayStop(); BCVoice.stop(true); }"):   # on the phone 🎙 Tap and talk stops too
            self.assertIn(part, phone)
        for part in ("speak: async (text, kind, me) =>", "fetchAudio(text)", "speakLocal(text, pick.lang, me)", "onListen: () => sayStop()"):
            self.assertIn(part, computer)

    def test_step_intro_line(self):
        """A step can start with a short line above its question (Daniel 3, step 1: the background in Daniel 1-2)."""
        js = read("web", "paths.js")
        for part in ('class="pv-intro pvx"', "intro: s.intro", "s.intro = pick(ts && ts.intro, es.intro)", "st.intro && !p.mine ? st.intro"):
            self.assertIn(part, js)
        p = json.loads(read("web", "paths", "daniel-3-fiery-furnace.json"))
        self.assertIn("Daniel 1–2", p["steps"][0]["intro"])
        for lang in ("es", "de"):
            self.assertIn("Daniel 1–2", p["i18n"][lang]["steps"][0]["intro"])
        self.assertIn('for k, most in (("intro", 160), ("apply", 200))', read("packaging", "build_paths.py"))

    def test_step_for_me_question(self):
        """🙋 "For me:": a step can ask what it means for the reader (Samson: every step), in all three languages."""
        js = read("web", "paths.js")
        for part in ('class="pv-apply"', 'T("For me:")', "s.apply = pick(ts && ts.apply, es.apply)", 'st.apply && !p.mine ? " " + T("For me:")'):
            self.assertIn(part, js)
        p = json.loads(read("web", "paths", "samson-strength-weakness-grace.json"))
        self.assertEqual(len(p["steps"]), 10)
        self.assertTrue(all(s.get("apply") for s in p["steps"]))
        for lang in ("es", "de"):
            self.assertTrue(all(s.get("apply") for s in p["i18n"][lang]["steps"]))
        self.assertIn('"For me:":', read("web", "i18n.js"))

    def test_sabbath_series(self):
        """🌅 The Sabbath in three parts: the biblical Sabbath, what Jesus said, and Romans 14, the seasons and life today."""
        ids = ("sabbath-1-the-biblical-sabbath", "sabbath-2-what-jesus-said", "sabbath-3-romans-14-seasons-today")
        parts = [load(os.path.join(bp.SRC_DIR, pid + ".json")) for pid in ids]
        self.assertEqual([p["series"]["session"] for p in parts], [1, 2, 3])
        self.assertEqual({p["series"]["id"] for p in parts}, {"the-sabbath"})
        need = (("Genesis 2:1-3", "Exodus 20:8-11", "Exodus 34:21", "Numbers 15:32-36", "Exodus 31:13-17", "Leviticus 23:32", "Isaiah 58:13-14"),
                ("Matthew 5:17-19", "Mark 2:23-28", "Mark 3:1-6", "Luke 13:10-17", "John 7:21-24", "Mark 7:7-9", "Luke 23:54-56"),
                ("Romans 14:1-6", "Romans 14:23", "John 14:15", "Leviticus 23:1-4", "Luke 22:15", "1 Corinthians 5:7-8", "Hebrews 4:1-11"))
        for p, refs in zip(parts, need):
            for r in refs:
                self.assertIn(r, p["required_refs"], p["id"])
            self.assertEqual(p["category"], "Foundations")
            self.assertTrue(all(s.get("apply") for s in p["steps"]), p["id"])          # 🙋 For me: in every step
        self.assertTrue(parts[1].get("red_letters"))                                     # what did Jesus say: His words in red
        facts = [f["text"] for s in parts[2]["steps"] for f in s["facts"]]
        for view in ("The seventh-day view", "The Lord's Day view", "The rest in Christ view"):   # each view, with its own verses
            self.assertEqual(sum(t.startswith(view) for t in facts), 1, view)
        self.assertTrue(any("The word sabbath does not stand in Romans 14" in t for t in facts))
        self.assertTrue(any(t.startswith("Outside the Bible, not Scripture") for t in facts))
        index = {x["id"]: x for x in load(os.path.join(bp.OUT_DIR, "index.json"))}
        for pid in ids:
            self.assertTrue(bp.share_ok(index[pid]["share"]), pid)
        self.assertTrue(bp.share_ok(parts[0]["series"]["share"]))
        self.assertIn('se.get("share") or', read("web", "build_share.py"))           # the series preview uses its own sentence

    def test_share_text_and_picture(self):
        """📣 A shared link's preview: a short whole sentence ("share", no "…") and a 1200×630 picture (og-<id>.jpg)."""
        sys.path.insert(0, os.path.join(ROOT, "web"))
        import build_share
        index = {x["id"]: x for x in json.loads(read("web", "paths", "index.json"))}
        for pid in ("i-am-who-jesus-says-he-is", "words-in-red-jesus-in-his-own-words", "samson-strength-weakness-grace"):
            x = index[pid]
            self.assertTrue(bp.share_ok(x["share"]), pid)
            for lang in ("es", "de"):
                self.assertTrue(bp.share_ok(x["i18n"][lang]["share"]), (pid, lang))
            self.assertEqual(build_share.share_image(x), f"paths/img/og-{pid}.jpg")
            self.assertEqual(build_share.jpeg_size(os.path.join(ROOT, "web", "paths", "img", f"og-{pid}.jpg")), (1200, 630))
        self.assertEqual(build_share.share_image(index["the-name"]), "paths/img/the-name.jpg")   # no wide picture yet: its card picture
        self.assertFalse(bp.share_ok("Cut off in the middle of a"))
        self.assertFalse(bp.share_ok("x" * 151 + "."))
        src = read("web", "build_share.py")
        self.assertIn('p.get("share") or p.get("opening_question", "")', src)
        self.assertIn('t.get("share") or t.get("opening_question", "")', src)

    def test_words_in_red(self):
        """🔴 "The words in red": the words of Jesus in red, in the King James, the Reina-Valera 1909 and Luther 1912.
        The path keeps only where the red starts and ends and a fingerprint of the verse; the page and the build
        compute the same fingerprint, and a verse that reads differently gets no red."""
        js = read("web", "paths.js")
        for part in ('class="pv-red"', "function fnv(t)", "${redHtml(b, c, v, t)}", "x.n === t.length && x.h === fnv(t)"):
            self.assertIn(part, js)
        src = read("packaging", "build_paths.py")
        for part in ("def red_marks(", "def jesus_words(", '"red_fix"', 'who") == "Jesus"'):
            self.assertIn(part, src)
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_paths_red", os.path.join(ROOT, "packaging", "build_paths.py"))
        bp = importlib.util.module_from_spec(spec); spec.loader.exec_module(bp)
        kjv = "And he said unto them, How is it that ye sought me? wist ye not that I must be about my Father’s business?"
        p = json.loads(read("web", "paths", "words-in-red-jesus-in-his-own-words.json"))
        self.assertTrue(p["red_letters"])
        self.assertNotIn("red_fix", p)
        marks = p["red"]["Luke 2:49"]
        self.assertEqual(len(marks), 3)   # KJV, Reina-Valera 1909, Luther 1912
        m = [x for x in marks if x["n"] == len(kjv) and x["h"] == bp.fnv(kjv)]
        self.assertEqual(len(m), 1)
        a, z = m[0]["s"][0]
        self.assertEqual(kjv[a:z], "How is it that ye sought me? wist ye not that I must be about my Father’s business?")
        self.assertNotIn("And he said", kjv[a:z])
        for lang in ("es", "de"):
            self.assertNotIn("red", p["i18n"][lang])
        # Mark 8:34: the King James markup puts the narration in red; red_fix leaves only His words
        mk = "And when he had called the people unto him with his disciples also, he said unto them, Whosoever will come after me, let him deny himself, and take up his cross, and follow me."
        m = [x for x in p["red"]["Mark 8:34"] if x["n"] == len(mk) and x["h"] == bp.fnv(mk)][0]
        self.assertTrue(mk[m["s"][0][0]:].startswith("Whosoever will come after me"))
        # John 3:16-17: Bibles differ on whether Jesus is still speaking, so the path keeps them black (verses 3-8 are red)
        self.assertNotIn("John 3:16", p["red"]); self.assertNotIn("John 3:17", p["red"]); self.assertIn("John 3:8", p["red"])
        # the Great Commission (step 11) is red, without the closing "Amen"
        mt = "Teaching them to observe all things whatsoever I have commanded you: and, lo, I am with you alway, even unto the end of the world. Amen."
        m = [x for x in p["red"]["Matthew 28:20"] if x["n"] == len(mt) and x["h"] == bp.fnv(mt)][0]
        self.assertTrue(mt[m["s"][0][0]:m["s"][0][1]].endswith("end of the world."))
        self.assertEqual(len(p["steps"]), 11)
        self.assertIn("Matthew 28:16-20", p["steps"][10]["refs"])
        iam = json.loads(read("web", "paths", "i-am-who-jesus-says-he-is.json"))
        self.assertIn("Mark 14:61-64", iam["steps"][3]["refs"])   # "I am" before the high priest, next to John 8:58
        self.assertEqual(json.loads(read("web", "paths", "i-am-who-jesus-says-he-is.json"))["category"], "Name & Word")
        ids = {x["id"] for x in json.loads(read("web", "prayers.json"))["prayers"]}
        for pid in ("i-am-who-jesus-says-he-is", "words-in-red-jesus-in-his-own-words"):
            self.assertIn("path-" + pid, ids)
            for lang in ("es", "de"):
                self.assertIn("path-" + pid, json.loads(read("web", f"prayers.{lang}.json"))["prayers"])

    def test_path_first_screen_has_scripture_list(self):
        js = read("web", "paths.js")
        self.assertIn("function scriptureList(p)", js)
        self.assertIn("Scriptures in this path", js)
        self.assertIn("S.step === 0 ? scriptureList(p)", js)

    def test_bible_study_groups_only_under_community(self):
        js = read("web", "paths.js")
        # the Friday night (Bible Study Groups) studies are not in the Study Paths tab or its buttons; Community still lists them
        self.assertIn("p.category !== COMMUNITY && p.category !== GROUPS", js)
        self.assertIn("const chips = [ALL, BUSY].concat(", js)
        self.assertNotIn("S.filter === GROUPS", js)
        self.assertIn("groups = L.filter(p => p.category === GROUPS)", js)

    def test_make_your_own_and_community(self):
        js = read("web", "paths.js")
        for part in ("Study Paths / Community", "pv-segb", "communityView", "＋ Make your own study path", "editPath", "normRef", "edAddRef",
                     "A.findVerses", "edWords", "Paleo-Hebrew", "data-opt=\"${opt}\"", "my_note", "autoQuiz", "VIS", "sendToCommunity",
                     "openShared", "v: 2", "findPaths", "openCommunity"):
            self.assertIn(part, js)
        self.assertEqual(js.count('class="pnote"'), 1)          # the maker's own note is never drawn as commentary...
        self.assertIn('class="pv-cnote"', js); self.assertIn("not Scripture, and not checked by BibleChat", js)   # ...but labelled as theirs
        phone, computer = read("web", "index.html"), read("bibleask", "web", "index.html")
        for part in ('data-tab="paths"', "BCPaths.findPaths", "findVerses:", "Study Paths about this"):
            self.assertIn(part, phone)
        for part in ('id="sidePaths"', "Study Paths / Community", "data-openpath", "findVerses:", "/api/find?bible="):
            self.assertIn(part, computer)
        self.assertIn('path == "/api/find"', read("bibleask", "server.py"))
        index = load(os.path.join(bp.OUT_DIR, "index.json"))
        self.assertTrue(all(x["books"] for x in index))                          # a search for a book finds its paths

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_search_finds_study_paths(self):
        script = """global.document = undefined; const P = require(process.argv[1]); console.log("ok");"""
        r = subprocess.run(["node", "-e", script, os.path.join(ROOT, "web", "paths.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        index = load(os.path.join(bp.OUT_DIR, "index.json"))
        hay = " ".join([x for p in index if "garden" in p["id"] for x in [p["title"], p["opening_question"]] + p["step_questions"]]).lower()
        self.assertIn("adam", hay); self.assertIn("eve", hay)                    # "Adam Eve" in a search finds The Garden, the serpent and Cain

    def test_card_grid_layout(self):
        js = read("web", "paths.js")
        for part in ("pv-chips", "pv-grid", "pv-pc-img", "pv-pc-meta", "pv-dots", "pv-pc-steps", "pv-tick", "pv-jump", "pv-track",
                     "grid-template-columns:repeat(2,", "grid-template-columns:repeat(3,", "pv-dark"):
            self.assertIn(part, js)
        for part in ("pv-pc-share", "pv-sharewide", "📤 Send to someone", "sms:?&body=", "https://wa.me/?text=", "mailto:?subject=",
                     "shareHash(p, 0)", "Someone shared this study path with you",
                     "Bible Study Groups", "Add your own study path", "Legacy Standard Bible (LSB)", "formsubmit.co/ajax/", "issues/new?title=", "Read in ",
                     "pv-shareall", "#/paths/series/", "pv-serqr", "pv-qrbig", "prefers-reduced-motion", "pv-a-fire", "pv-a-mist", "pv-a-rainbow", "pv-ember",
                     "facebook.com/sharer", "x.com/intent", "t.me/share", "pinterest.com/pin", "linkedin.com/sharing", "reddit.com/submit", "pv-so-tt", "shareCard"):
            self.assertIn(part, js)                                                  # a path can be sent to someone
        sw = read("web", "sw.js")
        self.assertIn('"paths/" + p.image', sw)                                     # pictures work offline
        self.assertIn(r"/paths/img/[a-z0-9-]+\.jpg", read("bibleask", "server.py"))  # and on the computer

    def test_commentary_only_with_its_label(self):
        js = read("web", "paths.js")
        for kind, lab in bp.NOTES.items():
            self.assertIn(f'{kind}: "{lab}"', js)
        self.assertEqual(js.count('class="pnote"'), 1)          # one place draws commentary...
        self.assertIn("<h4>${esc(LABEL[kind])}</h4>", js)       # ...and it always starts with the label
        self.assertIn("if(!LABEL[kind]) continue;", js)          # nothing unlabelled gets through
        self.assertIn("not Scripture", js)

    def test_both_versions_carry_study_paths(self):
        phone, computer = read("web", "index.html"), read("bibleask", "web", "index.html")
        for page, src in ((phone, 'src="paths.js"'), (computer, 'src="/paths.js"')):
            for part in (src, 'id="pathsView"', "pathsBtn", "BCPaths.mount", "Make a study path", 'id="homePaths"'):
                self.assertIn(part, page)
        self.assertIn("BCPaths.openHash", phone)                 # links and QR codes open a path
        self.assertIn("/^#\\/paths?(\\/|$)/", phone)
        for part in ('property="og:image"', 'name="twitter:card"', "og-studypaths.jpg"):
            self.assertIn(part, phone)                                                # a posted link shows a picture   # "#/paths" opens the list of all Study Paths
        sw = read("web", "sw.js")
        for part in ('"paths.js"', '"paths/index.json"', '"quoted.json"', '"paths/" + p.id'):
            self.assertIn(part, sw)                               # works offline
        study = read("web", "build_study.py")                   # the phone build (pages.yml runs build_study.py)
        for part in ('"paths.js", "quoted.json"', 'os.path.join(web, "paths")'):
            self.assertIn(part, study)
        self.assertIn("build_study.py site", read(".github", "workflows", "pages.yml"))
        spec = read("BibleChat.spec")
        self.assertIn('("web/paths", "web/paths")', spec); self.assertIn('("web/paths.js", "web")', spec)
        i18n = read("web", "i18n.js")
        self.assertIn(".pvx", i18n)                               # path content is never run through the translator
        for phrase in ("📜 Study Paths", "What do you see?", "Questions and answers", "Why this question?", "Show the answer"):
            self.assertIn(f'"{phrase}":', i18n)

    def test_computer_serves_the_same_study_files(self):
        from bibleask import studyfiles
        self.assertEqual(studyfiles.get("books.json")[0], "Genesis")
        kjv = studyfiles.get("kjv/0.json"); self.assertIn("1:1", kjv)
        self.assertTrue(any(isinstance(w, list) and w[1].startswith("H") for w in kjv["1:1"]))
        x = studyfiles.get("xref/0.json")["1:1"][0]; self.assertEqual(len(x), 6)            # book, ch, v, ch2, v2, votes
        self.assertIn("H216", studyfiles.get("dict/H0.json"))
        self.assertTrue(studyfiles.get("where/H2.json")["H216"])
        self.assertIsNone(studyfiles.get("../server.py"))
        from bibleask.server import shared_web_dir
        self.assertTrue(os.path.exists(os.path.join(shared_web_dir(), "paths", "index.json")))

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_question_choice(self):
        # the strongest questions first, at least one of each kind, never more than the path shows
        script = """const P = require(process.argv[1]); const p = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const c = P.choose(p); console.log(JSON.stringify({n: c.pick.length, rest: c.rest.length, types: [...new Set(c.pick.map(q => q.type))].sort(),
  sorted: c.pick.every((q, i) => !i || c.pick[i - 1].rank >= q.rank), refs: P.parseRef('John 17:11-12'), whole: P.parseRef('Jubilees 4-5')}));"""
        for f in SOURCES:
            built = os.path.join(bp.OUT_DIR, os.path.basename(f))
            r = subprocess.run(["node", "-e", script, os.path.join(ROOT, "web", "paths.js"), built], capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            out, p = json.loads(r.stdout), load(built)
            self.assertEqual(out["n"], p.get("show", 8)); self.assertEqual(out["n"] + out["rest"], len(p["quiz"]))
            self.assertEqual(out["types"], sorted({q["type"] for q in p["quiz"]}))
            self.assertTrue(out["sorted"])
            self.assertEqual(out["refs"], {"book": "John", "c1": 17, "v1": 11, "c2": 17, "v2": 12})
            self.assertEqual(out["whole"], {"book": "Jubilees", "c1": 4, "v1": None, "c2": 5, "v2": None})


class PathFindTest(unittest.TestCase):
    """The Study Paths list has a search bar that stays at the top and topic sections that open and close."""

    def test_search_bar_and_sections(self):
        js = read("web", "paths.js")
        self.assertIn('id="pvFind"', js)                      # the search field
        self.assertRegex(js, r"\.pv-find\{position:sticky")    # it stays at the top while the list scrolls
        self.assertIn("function sectionedGrid", js)           # topic sections
        self.assertIn("wirePathFind();", js)                  # wired up after the list is drawn
        # the step pages already use class pv-sec for their own sections: the list must use another name
        self.assertIn('class="pv-tsec"', js)
        self.assertNotIn('<details class="pv-sec" data-name', js)
        # which sections are open is kept on the phone only
        self.assertIn("localStorage", js[js.index("const SEC_KEY"):js.index("function sectionedGrid")])

    def test_community_has_sticky_search_and_sections(self):
        js = read("web", "paths.js")
        body = js[js.index("function communityView"):js.index("function blankStep")]
        self.assertIn('id="pvFind"', body)                      # the same search bar as Study Paths
        self.assertIn('class="pv-tsec"', body)                  # sections that open and close
        self.assertLess(body.index("GRP_SEC, \"👥 \""), body.index("Community study paths"))   # the Bible study groups come first
        self.assertIn("wirePathFind(); return; }", js)          # wired up after the Community screen is drawn
        self.assertIn("COMM_KEY", js)                           # Community remembers its own open sections, on the phone only

    def test_prayers_list_has_sticky_search_and_sections(self):
        js = read("web", "prayers.js")
        self.assertRegex(js, r"\.pr-findbar\{position:sticky")
        self.assertIn('<details class="pr-tsec${S.q ? " sw-q" : ""}"', js)
        self.assertIn("wireListBar(d);", js)
        self.assertIn("localStorage", js[js.index("const SEC_KEY"):js.index("function wireListBar")])

    def test_share_has_save_image_and_copy_caption(self):
        pr, ix = read("web", "prayers.js"), read("web", "index.html")
        self.assertIn("pr-savepic", pr); self.assertIn("pr-copycap", pr); self.assertIn("function captionText", pr)
        self.assertIn('id="viCopy"', ix); self.assertIn("function viCaption", ix)


if __name__ == "__main__":
    unittest.main()
