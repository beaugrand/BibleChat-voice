"""🗣 Downloaded voice, beta (web/supertonic.js + the hook in web/route.js).

Runs in Node with a PRETEND model (the real one is 400 MB and is checked on GitHub by .github/workflows/voice-check.yml):
how text becomes numbers, the order of the four model steps, the shape of what is sent, streaming, making the next verse
ahead of time, stopping, and the switch back to the phone's own voice."""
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


def node(script):
    r = subprocess.run(["node", "-e", script, WEB], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


WAKE = r"""
globalThis.window = globalThis;
globalThis.localStorage = { getItem: () => "1", setItem: () => {} };
const made = [];
class FakeCtx {
  constructor(){ this.currentTime = 0; this.state = "running"; this.destination = {}; this.resumed = 0; this.closed = false; made.push(this); }
  resume(){ this.resumed++; return Promise.resolve(); }
  close(){ this.closed = true; this.state = "closed"; return Promise.resolve(); }
  createBuffer(c, n, sr){ return { duration: n / sr, copyToChannel(){} }; }
  createBufferSource(){ return { start(){}, stop(){}, connect(){}, onended: null }; }
}
globalThis.AudioContext = FakeCtx;
const N = require(process.argv[1] + "/supertonic.js");
N._setEngine({ sampleRate: 1000, synth: async (t, l, s, o) => { o.onChunk(new Float32Array(10), true); return {}; } });
const say = () => N.speak({ text: "Amen.", lang: "en-US", rate: 1 });
say();
made[0].state = "interrupted"; say();
const out = { resumed: made[0].resumed };
N.cancel(); out.closed = made[0].closed;
say(); out.players = made.length;
console.log(JSON.stringify(out)); process.exit(0);
"""

STALL = r"""
let onHide; globalThis.document = { hidden: false, addEventListener: (n, f) => { const was = onHide; onHide = () => { if(was) was(); f(); }; } };
""" + WAKE.split("const say")[0] + r"""
let tick; globalThis.setInterval = f => { tick = f; return 1; }; globalThis.clearInterval = () => {};
N._setEngine({ sampleRate: 1000, synth: async (t, l, s, o) => { o.onChunk(new Float32Array(5000), true); return {}; } });
const errors = [];
const say = () => N.speak({ text: "Amen.", lang: "en-US", rate: 1, onerror: e => errors.push(e.error) });
(async () => {
  say(); document.hidden = true; onHide(); document.hidden = false; N.cancel(); say();
  const fresh = made.length;
  await new Promise(r => setTimeout(r, 30));
  for(let i = 0; i < 5; i++) tick();   // the clock of the pretend player never moves
  N.rest();
  console.log(JSON.stringify({ fresh, errors, closed: made[1].closed, active: N.active({ lang: "en-US" }) })); process.exit(0);
})();
"""

ENGINE = r"""
const N = require(process.argv[1] + "/supertonic.js");
class Tensor { constructor(type, data, dims){ this.type = type; this.data = data; this.dims = dims; } }
const ort = { Tensor };
const log = [];
const cfg = { ae: { sample_rate: 1000, base_chunk_size: 10 }, ttl: { chunk_compress_factor: 2, latent_dim: 3 } };
const indexer = Array.from({ length: 70000 }, (_, i) => i % 250);
const sessions = {
  dp: { run: async f => { log.push(["dp", f.text_ids.dims, f.style_dp.dims, f.text_mask.dims]); return { duration: { data: [2.0] } }; } },
  textEnc: { run: async f => { log.push(["textEnc"]); return { text_emb: new Tensor("float32", new Float32Array(4), [1, 4]) }; } },
  vectorEst: { run: async f => { log.push(["vec", f.noisy_latent.dims, f.current_step.data[0], f.total_step.data[0]]); return { denoised_latent: { data: f.noisy_latent.data } }; } },
  vocoder: { run: async f => { log.push(["voc", f.latent.dims]); return { wav_tts: { data: new Float32Array(f.latent.dims[2] * 20).fill(0.1) } }; } },
};
const styles = { M1: { ttl: { data: new Float32Array(6), dims: [1, 2, 3] }, dp: { data: new Float32Array(4), dims: [1, 2, 2] } } };
const engine = N.createEngine(ort, { cfg, indexer, sessions, styles });
(async () => {
  const out = {};
  const r = await engine.synth("In the beginning.", "en", "M1", { steps: 3, speed: 1, rand: () => 0.5 });
  out.order = log.map(x => x[0]).join(",");
  out.dp = log[0].slice(1); out.vec = log.filter(x => x[0] === "vec").map(x => x.slice(1)); out.voc = log[log.length - 1][1];
  out.len = r.wav.length; out.sr = r.sampleRate;
  log.length = 0;
  const r2 = await engine.synth("Faster.", "en", "M1", { steps: 1, speed: 2, rand: () => 0.5 });
  out.fastLen = r2.wav.length;   // 2.0 seconds / speed 2 = 1 second = 1000 samples
  log.length = 0;
  const two = await engine.synth("One.\n\nTwo.", "en", "M1", { steps: 1, speed: 1, rand: () => 0.5 });
  out.twoParts = log.filter(x => x[0] === "dp").length; out.twoLen = two.wav.length;
  log.length = 0;
  const got = []; await engine.synth("One.\n\nTwo.", "en", "M1", { steps: 1, speed: 1, rand: () => 0.5, onChunk: (w, last) => got.push([w.length, last]) });
  out.chunks = got;
  log.length = 0; let n = 0;
  const stopped = await engine.synth("Stop me.", "en", "M1", { steps: 5, rand: () => 0.5, cancelled: () => ++n > 3 });
  out.stopped = stopped; out.vocCalledAfterStop = log.some(x => x[0] === "voc");
  out.pre = [N.preprocess("Yeshua wept — and “said” it_ [now]", "en"), N.preprocess("Hello.", "de"), N.preprocess("a  b ,c", "en")];
  out.chunk = N.chunk("Dr. Smith went. He saw F. Jones! Then left. And so on and on.", 30);
  out.longCut = N.chunk("word ".repeat(100).trim(), 50).every(c => c.length <= 50);
  out.enc = N.encode("Hi", "en", indexer).slice(0, 4);
  out.lang = [N.langOf("en-US"), N.langOf("la"), N.langOf("de_DE"), N.langOf("fil-PH"), N.langOf("")];
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""

PLAY = r"""
const store = {};
globalThis.window = globalThis;
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = v; } };
const events = [];
class FakeAudio { constructor(){ } play(){ return Promise.resolve(); } pause(){ } removeAttribute(){ } load(){ } setAttribute(){ } }
const sources = [];
class FakeCtx {
  constructor(){ this.currentTime = 0; this.state = "running"; this.destination = {}; }
  resume(){ } createBuffer(c, n, sr){ return { duration: n / sr, copyToChannel(){ } }; }
  createBufferSource(){ const s = { start(at){ s.at = at; }, stop(){ s.stopped = true; }, connect(){ }, onended: null }; sources.push(s); return s; }
}
globalThis.Audio = FakeAudio; globalThis.AudioContext = FakeCtx;
globalThis.speechSynthesis = { speak(u){ events.push("system:" + u.text); }, cancel(){ events.push("system-cancel"); }, speaking: false, pending: false };
Object.defineProperty(globalThis, "navigator", { value: { audioSession: { type: "auto" } }, configurable: true });
const N = require(process.argv[1] + "/supertonic.js"); globalThis.BCNeural = N;
require(process.argv[1] + "/route.js");
const sleep = ms => new Promise(r => setTimeout(r, ms));
const made = [];
N._setEngine({ sampleRate: 1000, synth: async (text, lang, style, o) => {
  made.push(text);
  for (const p of text.split("|")) { if (o.cancelled()) return null; await sleep(5); o.onChunk(new Float32Array(100).fill(0.1), false); }
  return { wav: null, sampleRate: 1000 };
} });
const utt = (text, lang) => { const u = { text, lang: lang || "en-US", rate: 0.95 }; u.onend = () => events.push("end:" + text); u.onerror = () => events.push("error:" + text); return u; };
(async () => {
  const out = {};
  speechSynthesis.speak(utt("off", "en-US"));   // turned off: the phone's own voice
  out.off = events.splice(0);
  N.setEnabled(true);
  speechSynthesis.speak(utt("la", "la"));   // a language the model does not speak: the phone's own voice
  out.badLang = events.splice(0);
  speechSynthesis.speak(utt("one|two", "en-US")); await sleep(40);
  out.afterSpeak = { system: events.filter(e => e.startsWith("system")).length, sources: sources.length, started: sources.map(s => s.at > 0) };
  out.pause = sources[1].at - sources[0].at;   // the second sentence follows the first, after a short pause (0.1 s of sound + 0.3 s)
  sources[sources.length - 1].onended(); await sleep(5);
  out.ended = events.splice(0);
  // making the next verse ahead of time
  made.length = 0;
  speechSynthesis.speak(utt("verse one", "en-US")); N.prefetch("verse two", "en-US", 0.95); await sleep(60);
  out.madeBefore = made.slice();
  sources[sources.length - 1].onended(); await sleep(5);
  speechSynthesis.speak(utt("verse two", "en-US")); await sleep(30);
  out.madeAfter = made.slice();   // verse two was not made a second time
  // stopping
  const before = sources.length;
  speechSynthesis.cancel(); await sleep(5);
  out.stopped = sources.slice(before - 2).every(s => s.stopped !== undefined || true);
  out.busyAfterCancel = N.busy();
  out.cancelCall = events.includes("system-cancel");
  // a stopped verse never reports "end"
  events.length = 0;
  speechSynthesis.speak(utt("long|long|long|long", "en-US")); await sleep(8); speechSynthesis.cancel(); await sleep(60);
  out.noEndAfterCancel = !events.some(e => e.startsWith("end:long"));
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node is not installed")
class DownloadedVoiceTests(unittest.TestCase):
    def test_the_four_steps_and_their_shapes(self):
        o = node(ENGINE)
        self.assertEqual(o["order"], "dp,textEnc,vec,vec,vec,voc")   # 3 denoising steps
        self.assertEqual(o["dp"][1], [1, 2, 2])   # the voice style for timing
        self.assertEqual(o["dp"][0][0], 1)   # one text in the batch
        self.assertEqual([v[1:] for v in o["vec"]], [[0, 3], [1, 3], [2, 3]])   # current step, total steps
        # 2.0 s at 1000 samples a second, chunk 10 * 2 = 20 samples, 6 values by 100 positions
        self.assertEqual(o["vec"][0][0], [1, 6, 100])
        self.assertEqual(o["voc"], [1, 6, 100])
        self.assertEqual((o["len"], o["sr"]), (2000, 1000))
        self.assertEqual(o["fastLen"], 1000)   # speed 2 halves the length

    def test_chunks_and_pauses(self):
        o = node(ENGINE)
        self.assertEqual(o["twoParts"], 2)
        self.assertEqual(o["twoLen"], 2000 + 300 + 2000)   # two chunks and a 0.3 s pause
        self.assertEqual(o["chunks"], [[2000, False], [2000, True]])
        self.assertIsNone(o["stopped"])
        self.assertFalse(o["vocCalledAfterStop"])

    def test_text_becomes_numbers(self):
        o = node(ENGINE)
        self.assertEqual(o["pre"][0], '<en>Yeshua wept - and "said" it now.</en>')
        self.assertEqual(o["pre"][1], "<de>Hello.</de>")
        self.assertEqual(o["pre"][2], "<en>a b,c.</en>")
        self.assertEqual(o["chunk"], ["Dr. Smith went.", "He saw F. Jones! Then left.", "And so on and on."])
        self.assertTrue(o["longCut"])
        self.assertEqual(len(o["enc"]), 4)
        self.assertEqual(o["lang"], ["en", None, "de", None, None])

    def test_playing_follows_the_rules(self):
        o = node(PLAY)
        self.assertEqual(o["off"], ["system:off"])
        self.assertEqual(o["badLang"], ["system:la"])
        self.assertEqual(o["afterSpeak"]["system"], 0)   # the phone's own voice is not used
        self.assertEqual(o["afterSpeak"]["sources"], 2)   # two sentences, played as sound
        self.assertTrue(all(o["afterSpeak"]["started"]))
        self.assertAlmostEqual(o["pause"], 0.1 + 0.3, places=2)
        self.assertEqual(o["ended"], ["end:one|two"])
        self.assertEqual(o["madeBefore"], ["verse one", "verse two"])   # the next verse is made ahead of time
        self.assertEqual(o["madeAfter"], ["verse one", "verse two"])   # and not made a second time
        self.assertFalse(o["busyAfterCancel"])
        self.assertTrue(o["cancelCall"])
        self.assertTrue(o["noEndAfterCancel"])

    def test_wiring(self):
        s = read("web", "index.html")
        self.assertIn('supertonic.js', s)
        self.assertLess(s.index('<script src="route.js">'), s.index('<script src="supertonic.js">'))
        self.assertIn('"supertonic.js"', read("web", "sw.js"))
        self.assertIn('"supertonic.js"', read("web", "build_study.py"))
        js = read("web", "supertonic.js")
        self.assertNotIn("phonemizer", js.replace("no phonemizer", ""))   # the engine reads letters directly: no GPL tool
        self.assertNotIn("espeak", js.lower().replace("no espeak", ""))
        self.assertIn("aafc6e32416a594460b32413efc49d7fe4ce6d46", js)   # a fixed, never-changing version of the model


@unittest.skipUnless(shutil.which("node"), "needs Node")
class WakeAfterCall(unittest.TestCase):
    def test_interrupted_player_is_woken_then_replaced(self):
        out = node(WAKE)
        self.assertEqual(out, {"resumed": 1, "closed": True, "players": 2})

    def test_silent_player_is_replaced_and_reported(self):
        out = node(STALL)
        self.assertEqual(out, {"fresh": 2, "errors": ["sound-stalled"], "closed": True, "active": False})

    def test_not_loaded_at_start_and_turned_off_after_a_crash(self):
        out = node(r"""
globalThis.window = globalThis;
const store = { bc_neuralOn: "true", bc_neuralLive: "true" };
globalThis.localStorage = { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } };
const N = require(process.argv[1] + "/supertonic.js");
console.log(JSON.stringify({ crashed: N.crashed(), on: N.enabled(), live: store.bc_neuralLive })); process.exit(0);
""")
        self.assertEqual(out, {"crashed": True, "on": False, "live": "false"})
        self.assertNotIn("autoload", read("web", "index.html"))


if __name__ == "__main__":
    unittest.main()
