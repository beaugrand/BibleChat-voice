// Checks the downloaded voice end to end with the REAL model files (run by .github/workflows/voice-check.yml).
// It runs web/supertonic.js with onnxruntime-web (WebAssembly, one thread: the same engine the phone uses).
// Usage: node packaging/verify_supertonic.mjs MODEL_DIR OUT_DIR
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ort = require("onnxruntime-web");
const N = require("../web/supertonic.js");
const [modelDir, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
ort.env.wasm.numThreads = 1;

const report = { files: {}, runs: [], problems: [] };
const read = p => fs.readFileSync(path.join(modelDir, p));
for (const [p] of N.FILES) {
  const f = path.join(modelDir, p);
  if (!fs.existsSync(f)) { report.problems.push("missing " + p); continue; }
  const b = fs.readFileSync(f);
  report.files[p] = { bytes: b.length, sha256: crypto.createHash("sha256").update(b).digest("hex") };
}
if (report.problems.length) { console.log(JSON.stringify(report, null, 1)); process.exit(1); }

const cfg = JSON.parse(read("onnx/tts.json")), indexer = JSON.parse(read("onnx/unicode_indexer.json"));
report.cfg = { sample_rate: cfg.ae.sample_rate, base_chunk_size: cfg.ae.base_chunk_size, chunk_compress_factor: cfg.ttl.chunk_compress_factor, latent_dim: cfg.ttl.latent_dim };
const styles = {};
for (const s of N.STYLES) styles[s] = N.parseStyle(JSON.parse(read("voice_styles/" + s + ".json")));
const sessions = {};
const t0 = Date.now();
for (const [k, p] of [["dp", "onnx/duration_predictor.onnx"], ["textEnc", "onnx/text_encoder.onnx"], ["vectorEst", "onnx/vector_estimator.onnx"], ["vocoder", "onnx/vocoder.onnx"]]) {
  sessions[k] = await ort.InferenceSession.create(new Uint8Array(read(p)), { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
  report["inputs_" + k] = sessions[k].inputNames; report["outputs_" + k] = sessions[k].outputNames;
}
report.loadMs = Date.now() - t0;
const engine = N.createEngine(ort, { cfg, indexer, sessions, styles });

function wav(samples, sr) {
  const b = Buffer.alloc(44 + samples.length * 2);
  b.write("RIFF", 0); b.writeUInt32LE(36 + samples.length * 2, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16);
  b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34);
  b.write("data", 36); b.writeUInt32LE(samples.length * 2, 40);
  for (let i = 0; i < samples.length; i++) b.writeInt16LE(Math.round(Math.max(-1, Math.min(1, samples[i])) * 32767), 44 + i * 2);
  return b;
}
const jobs = [
  ["M1", "en", "In the beginning God created the heaven and the earth."],
  ["F1", "en", "Yeshua wept. Jesus answered, Verily, verily, I say unto thee, Except a man be born again, he cannot see the kingdom of God."],
  ["M1", "es", "En el principio creó Dios los cielos y la tierra."],
  ["M1", "de", "Am Anfang schuf Gott Himmel und Erde."],
];
for (const [style, lang, text] of jobs) {
  const t = Date.now();
  const r = await engine.synth(text, lang, style, {});
  const ms = Date.now() - t, w = r.wav, sec = w.length / r.sampleRate;
  let sum = 0, peak = 0, bad = 0;
  for (const x of w) { if (!Number.isFinite(x)) bad++; sum += x * x; peak = Math.max(peak, Math.abs(x)); }
  const rms = Math.sqrt(sum / w.length);
  const run = { style, lang, chars: text.length, seconds: +sec.toFixed(2), makeMs: ms, speedX: +(sec / (ms / 1000)).toFixed(2), rms: +rms.toFixed(4), peak: +peak.toFixed(3), badSamples: bad };
  report.runs.push(run);
  if (bad) report.problems.push("non-numbers in sound: " + JSON.stringify(run));
  if (rms < 0.005) report.problems.push("silent: " + JSON.stringify(run));
  if (sec < 0.8 || sec > text.length * 0.2) report.problems.push("odd length: " + JSON.stringify(run));
  fs.writeFileSync(path.join(outDir, `${style}-${lang}.wav`), wav(w, r.sampleRate));
}
fs.writeFileSync(path.join(outDir, "report.json"), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report, null, 1));
process.exit(report.problems.length ? 1 : 0);
