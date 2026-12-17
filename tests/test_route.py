"""🔈 Bluetooth route (web/route.js): spoken text plays a silent sound so the phone keeps it on the Bluetooth speaker.

Runs in Node with a pretend phone: a pretend speechSynthesis and a pretend Audio."""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


HARNESS = r"""
const log = [];
class FakeAudio { constructor(src){ this.src = src; this.loop = false; log.push("new"); }
  play(){ log.push("play"); return Promise.resolve(); } pause(){ log.push("pause"); }
  removeAttribute(){} load(){} setAttribute(){} }
const synth = { speaking: false, pending: false, speak(u){ log.push("speak"); } };
globalThis.window = globalThis;
globalThis.Audio = FakeAudio; globalThis.speechSynthesis = synth;
Object.defineProperty(globalThis, "navigator", {value: { audioSession: { type: "auto" } }, configurable: true});
const R = require(process.argv[1] + "/route.js");
const out = {};
synth.speak({});
out.afterSpeak = log.slice(); out.type = navigator.audioSession.type; out.playing = R.playing();
synth.speak({});   // a second verse: no second silence
out.newCount = log.filter(x => x === "new").length;
R.release(); out.releasedPlaying = R.playing(); out.pauseLogged = log.includes("pause");
synth.speak({}); out.restarted = R.playing();
const uri = R.silenceUri();
const bin = Buffer.from(uri.split(",")[1], "base64");
out.uriHead = uri.slice(0, 22); out.riff = bin.slice(0, 4).toString(); out.size = bin.length; out.allSilent = bin.slice(44).every(b => b === 128);
R.release();
console.log(JSON.stringify(out));
process.exit(0);
"""


class RouteTests(unittest.TestCase):
    def test_wiring(self):
        self.assertIn('<script src="route.js"></script>', read("web", "index.html"))
        self.assertLess(read("web", "index.html").index('route.js'), read("web", "index.html").index('<script src="voice.js">'))
        self.assertIn('"route.js"', read("web", "sw.js"))
        self.assertIn('"route.js"', read("web", "build_study.py"))
        self.assertIn("BCRoute.release()", read("web", "voice.js"))   # the microphone opens: the silence stops

    @unittest.skipUnless(shutil.which("node"), "Node is not installed")
    def test_silence_plays_while_speaking(self):
        r = subprocess.run(["node", "-e", HARNESS, WEB], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(o["afterSpeak"], ["new", "play", "speak"])   # silence starts first, then the voice
        self.assertEqual(o["type"], "playback")
        self.assertTrue(o["playing"])
        self.assertEqual(o["newCount"], 1)
        self.assertFalse(o["releasedPlaying"])
        self.assertTrue(o["pauseLogged"])
        self.assertTrue(o["restarted"])
        self.assertEqual((o["uriHead"], o["riff"], o["size"]), ("data:audio/wav;base64,", "RIFF", 8044))
        self.assertTrue(o["allSilent"])


if __name__ == "__main__":
    unittest.main()
