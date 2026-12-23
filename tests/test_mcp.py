import os
import unittest
from unittest import mock

from bibleask import mcp_server as m


def call(name, **args):
    r = m.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}})
    return r["result"]["content"][0]["text"], r["result"]["isError"]


class ConnectorTest(unittest.TestCase):
    def test_initialize_and_tools_are_annotated(self):
        r = m.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
        self.assertEqual(r["result"]["serverInfo"]["name"], "biblechat")
        tools = m.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
        self.assertGreaterEqual(len(tools), 8)
        for t in tools:
            self.assertTrue(t["title"] and t["annotations"]["readOnlyHint"], t["name"])
            self.assertNotIn("_fn", t)

    def test_notification_gets_no_reply(self):
        self.assertIsNone(m.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_passage_and_search(self):
        t, err = call("get_passage", reference="John 3:16")
        self.assertFalse(err)
        self.assertIn("For God so loved the world", t)
        self.assertIn("beaugrand.github.io", t)
        t, _ = call("search_bible", query="change times and laws", limit=3)
        self.assertIn("Daniel 7:25", t)

    def test_study_tools(self):
        self.assertIn("H430", call("study_verse", reference="Genesis 1:1")[0])
        self.assertIn("ἀγάπη", call("strongs_word", number="G26")[0])
        self.assertIn("Revelation 1:7", call("cross_references", reference="Daniel 7:13", to_book="Revelation")[0])
        self.assertIn("Patmos", call("bible_dictionary", term="Patmos")[0])

    def test_list_content(self):
        t, err = call("list_content")
        self.assertFalse(err)
        self.assertIn("- forgiveness: Forgiveness: seventy times seven [Foundations]", t)
        self.assertIn("- ring-of-fire: The ring of fire [Protection]", t)
        self.assertIn("- lords-prayer: The Lord's Prayer", t)
        self.assertEqual(t.count("\n- "), len(m.all_paths()) + len(m.prayer_data()["prayers"]))

    def test_get_study_path(self):
        t, err = call("get_study_path", id="forgiveness")
        self.assertFalse(err)
        path = m.one_path("forgiveness")
        self.assertIn(path["title"], t)
        self.assertIn("Opening question: " + path["opening_question"], t)
        for i, s in enumerate(path["steps"], 1):
            self.assertIn(f"Step {i}: {s['question']}", t)
            if s.get("apply"):
                self.assertIn("For me: " + s["apply"], t)
            self.assertIn("Verses: " + "; ".join(s["refs"]), t)
        # verse text comes from the Bible files, exactly as get_passage gives it
        self.assertIn(call("get_passage", reference="Matthew 18:22")[0].split("\n\n")[1], t)
        self.assertIn("No study path", call("get_study_path", id="../../etc/passwd")[0])
        self.assertIn("No study path", call("get_study_path", id="nope")[0])

    def test_path_asks_for_the_ethiopian_canon(self):
        # 1 Enoch and Jubilees are not in the built-in KJV: no text from memory, and the agent is told to ask the person
        with mock.patch.object(m, "own_bibles", return_value=[]):
            t, _ = call("get_study_path", id="enoch-and-the-watchers")
        self.assertIn("(Not shown: 1 Enoch is not in the built-in King James Version.", t)
        self.assertIn("Not shown: Jubilees", t)
        self.assertIn("needs “ETH - Ethiopian Canon (public-domain English)”. Ask the person to add it in BibleChat "
                      "(⬇ Get free Bibles", t)
        self.assertNotIn("ten thousands of His holy ones", t)
        # public web service: the person is sent to the path in the app instead
        with mock.patch.object(m, "USE_OWN_BIBLES", False):
            t, _ = call("get_study_path", id="enoch-and-the-watchers")
        self.assertIn("Ask the person to open this study path in BibleChat (" + m.APP_URL + "p/enoch-and-the-watchers/)", t)
        # a path that needs nothing extra asks for nothing
        self.assertNotIn("Not shown", call("get_study_path", id="forgiveness")[0])

    def test_path_uses_the_ethiopian_canon_once_added(self):
        from bibleask import catalog, loaders, storage
        eth = loaders.load_bible(os.path.join(m.ROOT, "bibles", "eng-ethiopian-canon.zefania.xml"))
        eth.name = catalog.display_name("eng-ethiopian-canon.zefania.xml")
        mine = [{"id": "eth-test", "name": eth.name}]
        try:
            with mock.patch.object(m, "own_bibles", return_value=mine), \
                 mock.patch.object(storage, "open_bible", return_value=eth):
                t, _ = call("get_study_path", id="enoch-and-the-watchers")
        finally:
            m._mine.pop("eth-test", None)
        self.assertIn("(From ETH - Ethiopian Canon (public-domain English), not the King James Version. 1 Enoch is an "
                      "ancient Jewish book", t)
        self.assertIn("1 Enoch 1:9  And behold! He cometh with ten thousands of His holy ones", t)   # from the file
        self.assertNotIn("Not shown", t)
        self.assertNotIn("Ask the person", t)

    def test_get_prayer(self):
        t, err = call("get_prayer", id="ring-of-fire")
        self.assertFalse(err)
        p = next(x for x in m.prayer_data()["prayers"] if x["id"] == "ring-of-fire")
        self.assertIn("Prayer: The ring of fire", t)
        for para in p["text"]:
            self.assertIn(para, t)
        self.assertIn("Verses: " + "; ".join(p["refs"]), t)
        self.assertIn("a wall of fire round about", t)   # Zechariah 2:5, from the KJV file
        t, _ = call("get_prayer", id="lords-prayer")
        self.assertIn("Prayed by: Yeshua, teaching His disciples to pray", t)
        self.assertIn("Give us this day our daily bread", t)
        self.assertIn("No prayer", call("get_prayer", id="nope")[0])

    def test_get_file_format(self):
        t, err = call("get_file_format")
        self.assertFalse(err)
        self.assertIn("The BibleChat file format, version 1", t)
        self.assertIn("References only in refs", t)
        self.assertIn("closing_prayer | no |", t)
        self.assertNotIn("<", t.split("## Example")[0])   # plain text, no HTML tags
        import json
        example = json.loads(t.split("## Example (web/example.biblechat.json)\n\n")[1].split("\n\nPublished at")[0])
        self.assertEqual(example["format"], "biblechat")
        self.assertIn("#/import", t)

    def test_new_tools_are_read_only(self):
        for name in ("list_content", "get_study_path", "get_prayer", "get_file_format"):
            a = m._BY_NAME[name]["annotations"]
            self.assertTrue(a["readOnlyHint"])
            self.assertFalse(a["destructiveHint"])

    def test_unknown_tool(self):
        r = m.handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}})
        self.assertIn("error", r)


if __name__ == "__main__":
    unittest.main()
