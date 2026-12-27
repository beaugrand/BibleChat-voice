"""An app update (web/sw.js) must not throw away what the person downloaded, above all the 400 MB voice."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"

SCRIPT = r"""
const fs = require("fs");
const boxes = new Set(JSON.parse(process.argv[2])), on = {};
global.self = {addEventListener: (n, f) => { on[n] = f; }, clients: {claim: async () => {}}};
global.caches = {open: async () => ({delete: async () => {}}), keys: async () => [...boxes], delete: async k => boxes.delete(k)};
eval(fs.readFileSync(process.argv[1], "utf8"));
on.activate({waitUntil: p => p.then(() => console.log(JSON.stringify([...boxes])))});
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class AppUpdateTests(unittest.TestCase):
    def test_update_keeps_the_downloaded_voice(self):
        voice = re.search(r'CACHE = "(bc-voice-[^"]+)"', (WEB / "supertonic.js").read_text(encoding="utf-8")).group(1)
        out = subprocess.run(["node", "-e", SCRIPT, str(WEB / "sw.js"), '["%s", "bc-shell-v1"]' % voice],
                             capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.assertIn(voice, out)
        self.assertNotIn("bc-shell-v1", out)   # an old app copy is still cleared


if __name__ == "__main__":
    unittest.main()
