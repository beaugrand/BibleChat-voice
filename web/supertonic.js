/* BibleChat 🗣 Downloaded voice (beta): a voice that BibleChat plays itself, as real sound.

   Why: on an iPhone the built-in voice (speechSynthesis) can stay on the phone's own speaker even when a Bluetooth
   speaker or the car stereo is connected, and no setting in a web page can change that. Real sound (the Web Audio
   player) does follow the Bluetooth connection. So, when the person turns this on, BibleChat makes the speech itself
   with the Supertonic voice model and plays it as sound.

   How it works:
   - Nothing is downloaded until the person taps Download in 🗣 Choose a voice. The files (about 400 MB) come from
     Hugging Face, from one fixed, never-changing version (REV below), and are kept in the phone's own storage
     (Cache Storage "bc-voice-v1"), so the voice then works offline. Nothing the person says or reads is ever sent
     anywhere: the model runs on the phone (WebAssembly, web/ort/).
   - route.js hands every speak() call to this file when the voice is turned on and ready (and the language is one the
     model can speak); otherwise the phone's own voice is used, as before.
   - It reads one chunk of text at a time: duration, text encoder, 5 denoising steps, vocoder (4 model files).

   The text-to-sound steps below follow the MIT-licensed reference code of Supertone Inc. (github.com/supertone-inc/supertonic,
   web/helper.js, Copyright (c) 2025 Supertone Inc.). The model files are under the BigScience Open RAIL-M license:
   see THIRD_PARTY_NOTICES.md and the "Downloaded voice" box in 🗣 Choose a voice. Spoken text must never be passed
   off as a human voice: the voice box says it is machine made.

   tests/test_downloaded_voice.py drives this file in Node with a pretend model. */
"use strict";
const BCNeural = (() => {
  const W = typeof window !== "undefined" ? window : globalThis;
  const REPO = "supertone-oss-archive/supertonic-3", REV = "aafc6e32416a594460b32413efc49d7fe4ce6d46";   // a fixed version: it never changes
  const BASE = `https://huggingface.co/${REPO}/resolve/${REV}/`;
  const CACHE = "bc-voice-v1", KEY_ON = "neuralOn", KEY_STYLE = "neuralStyle", KEY_STEPS = "neuralSteps", KEY_LIVE = "neuralLive";
  const STYLES = ["M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5"];
  // [path, approximate size in bytes]: the sizes only drive the progress bar
  const FILES = [["onnx/tts.json", 8250], ["onnx/unicode_indexer.json", 278000], ["onnx/duration_predictor.onnx", 3700000],
    ["onnx/text_encoder.onnx", 36400000], ["onnx/vocoder.onnx", 101000000], ["onnx/vector_estimator.onnx", 257000000]]
    .concat(STYLES.map(s => ["voice_styles/" + s + ".json", 300000]));
  const LANGS = ["en", "ko", "ja", "ar", "bg", "cs", "da", "de", "el", "es", "et", "fi", "fr", "hi", "hr", "hu", "id", "it", "lt", "lv", "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sv", "tr", "uk", "vi"];
  const STEPS = 5, FAST_STEPS = 3, SPEED = 1.05, PAUSE_S = 0.3;   // denoising steps: 5 = better, 3 = faster; base speed; pause between sentences
  const store = {get: (k, d) => { try{ const v = W.localStorage.getItem("bc_" + k); return v == null ? d : JSON.parse(v); }catch(e){ return d; } },
                 set: (k, v) => { try{ W.localStorage.setItem("bc_" + k, JSON.stringify(v)); }catch(e){} }};

  /* ---------- text -> numbers (the model reads letters directly: no phonemizer, no GPL tool) ---------- */
  const EMOJI = /[\u{1F600}-\u{1F64F}\u{1F300}-\u{1F5FF}\u{1F680}-\u{1F6FF}\u{1F700}-\u{1F77F}\u{1F780}-\u{1F7FF}\u{1F800}-\u{1F8FF}\u{1F900}-\u{1F9FF}\u{1FA00}-\u{1FA6F}\u{1FA70}-\u{1FAFF}\u{2600}-\u{26FF}\u{2700}-\u{27BF}\u{1F1E6}-\u{1F1FF}]+/gu;
  const SWAPS = {"–": "-", "‑": "-", "—": "-", "_": " ", "\u201C": '"', "\u201D": '"', "\u2018": "'", "\u2019": "'", "´": "'", "`": "'", "[": " ", "]": " ", "|": " ", "/": " ", "#": " ", "→": " ", "←": " "};
  function langOf(tag){ const l = String(tag || "").toLowerCase().split(/[-_]/)[0]; return LANGS.includes(l) ? l : null; }
  function preprocess(text, lang){
    text = String(text).normalize("NFKD").replace(EMOJI, "");
    for(const k of Object.keys(SWAPS)) text = text.split(k).join(SWAPS[k]);
    text = text.replace(/[♥☆♡©\\]/g, "").split("@").join(" at ").split("e.g.,").join("for example, ").split("i.e.,").join("that is, ");
    text = text.replace(/ ,/g, ",").replace(/ \./g, ".").replace(/ !/g, "!").replace(/ \?/g, "?").replace(/ ;/g, ";").replace(/ :/g, ":").replace(/ '/g, "'");
    while(text.includes('""')) text = text.replace('""', '"');
    while(text.includes("''")) text = text.replace("''", "'");
    text = text.replace(/\s+/g, " ").trim();
    if(!/[.!?;:,'")\]}…。」』】〉》›»]$/.test(text)) text += ".";   // the model wants an ending mark
    return `<${lang}>${text}</${lang}>`;
  }
  function encode(text, lang, indexer){
    const t = preprocess(text, lang), ids = new Array(t.length);
    for(let i = 0; i < t.length; i++){ const c = t.codePointAt(i); ids[i] = c < indexer.length ? indexer[c] : -1; }
    return ids;
  }
  /* long text is read in chunks of about one sentence or two */
  function chunk(text, maxLen){
    maxLen = maxLen || 300;
    const out = [];
    for(let p of String(text).trim().split(/\n\s*\n+/).filter(x => x.trim())){
      p = p.trim();
      const sentences = splitSentences(p);
      let cur = "";
      for(const s of sentences){
        if(cur.length + s.length + 1 <= maxLen) cur += (cur ? " " : "") + s;
        else { if(cur) out.push(cur.trim()); cur = s; }
      }
      if(cur) out.push(cur.trim());
    }
    return out.flatMap(c => {   // a single very long sentence is cut at its last space before the limit
      const parts = [];
      while(c.length > maxLen){ let cut = c.lastIndexOf(" ", maxLen); if(cut < 1) cut = maxLen; parts.push(c.slice(0, cut).trim()); c = c.slice(cut).trim(); }
      if(c) parts.push(c);
      return parts;
    });
  }
  /* a full stop, ? or ! followed by a space ends a sentence, except after Mr. Dr. St. and a single capital letter.
     Older iPhones (before iOS 16.4) cannot read the "look behind" form, so they fall back to the simple one. */
  const SENTENCE_END = (() => {
    try{ return new RegExp("(?<!Mr\\.|Mrs\\.|Ms\\.|Dr\\.|Prof\\.|Sr\\.|Jr\\.|St\\.|vs\\.|etc\\.)(?<!\\b[A-Z]\\.)(?<=[.!?])\\s+"); }
    catch(e){ return null; }
  })();
  const splitSentences = p => SENTENCE_END ? p.split(SENTENCE_END) : p.replace(/([.!?])\s+/g, "$1\u0001").split("\u0001");
  function gaussian(rand){ const u1 = Math.max(1e-4, rand()), u2 = rand(); return Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2); }

  /* ---------- the engine: four model files in, sound out ---------- */
  function createEngine(ort, a){   // a: {cfg, indexer, sessions: {dp, textEnc, vectorEst, vocoder}, styles: {M1: {ttl, dp}}}
    const cfg = a.cfg, sr = cfg.ae.sample_rate, S = a.sessions;
    const tensor = (type, data, dims) => new ort.Tensor(type, data, dims);
    async function inferChunk(text, lang, style, steps, speed, rand, progress, yieldFn, cancelled){
      const ids = encode(text, lang, a.indexer), L = ids.length;
      const idT = tensor("int64", BigInt64Array.from(ids, x => BigInt(x)), [1, L]);
      const maskT = tensor("float32", new Float32Array(L).fill(1), [1, 1, L]);
      const styleDp = tensor("float32", style.dp.data, style.dp.dims), styleTtl = tensor("float32", style.ttl.data, style.ttl.dims);
      const dp = await S.dp.run({text_ids: idT, style_dp: styleDp, text_mask: maskT});
      const seconds = dp.duration.data[0] / speed;
      const enc = await S.textEnc.run({text_ids: idT, style_ttl: styleTtl, text_mask: maskT});
      const chunkSize = cfg.ae.base_chunk_size * cfg.ttl.chunk_compress_factor;
      const latentLen = Math.max(1, Math.ceil(Math.floor(seconds * sr) / chunkSize)), dim = cfg.ttl.latent_dim * cfg.ttl.chunk_compress_factor;
      let xt = new Float32Array(dim * latentLen); for(let i = 0; i < xt.length; i++) xt[i] = gaussian(rand);
      const latentMask = tensor("float32", new Float32Array(latentLen).fill(1), [1, 1, latentLen]);
      const totalT = tensor("float32", Float32Array.of(steps), [1]);
      for(let s = 0; s < steps; s++){
        if(cancelled && cancelled()) return null;   // stopped: give up at once
        if(progress) progress(s + 1, steps);
        if(yieldFn) await yieldFn();   // let the screen breathe between steps
        const out = await S.vectorEst.run({noisy_latent: tensor("float32", xt, [1, dim, latentLen]), text_emb: enc.text_emb, style_ttl: styleTtl,
          latent_mask: latentMask, text_mask: maskT, current_step: tensor("float32", Float32Array.of(s), [1]), total_step: totalT});
        xt = Float32Array.from(out.denoised_latent.data);
      }
      const voc = await S.vocoder.run({latent: tensor("float32", xt, [1, dim, latentLen])});
      const wav = voc.wav_tts.data;
      const keep = Math.min(wav.length, Math.max(1, Math.floor(seconds * sr)));   // the model's own length for this chunk
      return Float32Array.from(wav.subarray ? wav.subarray(0, keep) : wav.slice(0, keep));
    }
    /* text of any length -> sound. With o.onChunk, each chunk (about a sentence) is handed over as soon as it is made,
       so playing can begin early; without it, one Float32Array of everything (with short pauses) comes back. */
    async function synth(text, lang, styleName, o){
      o = o || {};
      const style = a.styles[styleName] || a.styles[Object.keys(a.styles)[0]];
      if(!style) throw new Error("no voice style");
      const parts = chunk(text, (lang === "ko" || lang === "ja") ? 120 : 300), pieces = [];
      let total = 0;
      for(let i = 0; i < parts.length; i++){
        if(o.cancelled && o.cancelled()) return null;
        const w = await inferChunk(parts[i], lang, style, o.steps || STEPS, o.speed || SPEED, o.rand || Math.random, o.progress, o.yieldFn, o.cancelled);
        if(!w) return null;
        if(o.onChunk){ o.onChunk(w, i === parts.length - 1); continue; }
        pieces.push(w); total += w.length;
        if(i < parts.length - 1){ const gap = new Float32Array(Math.floor(PAUSE_S * sr)); pieces.push(gap); total += gap.length; }
      }
      if(o.onChunk) return {wav: null, sampleRate: sr};
      const out = new Float32Array(total); let at = 0;
      for(const p of pieces){ out.set(p, at); at += p.length; }
      return {wav: out, sampleRate: sr};
    }
    return {synth, sampleRate: sr};
  }
  function parseStyle(j){   // a voice-style JSON file -> flat arrays
    return {ttl: {data: Float32Array.from(j.style_ttl.data.flat(Infinity)), dims: j.style_ttl.dims}, dp: {data: Float32Array.from(j.style_dp.data.flat(Infinity)), dims: j.style_dp.dims}};
  }

  /* ---------- the phone: download, keep, load, play (browser only) ---------- */
  let engine = null, loading = null, tok = 0, state = {phase: "idle", note: ""};
  const url = p => BASE + p;
  const listeners = [];
  const note = (phase, text) => { state = {phase, note: text || ""}; for(const f of listeners) try{ f(state); }catch(e){} };
  const supported = () => !!(W.caches && W.WebAssembly && W.Audio && W.Blob && W.URL && W.fetch);
  async function cacheOpen(){ return await W.caches.open(CACHE); }
  async function isInstalled(){ try{ const c = await cacheOpen(); for(const [p] of FILES) if(!(await c.match(url(p)))) return false; return true; }catch(e){ return false; } }
  /* Download everything not yet kept. Progress: onProgress(doneBytes, totalBytes, fileName). Safe to run again after a stop:
     files already kept are skipped. */
  async function install(onProgress, signal){
    if(!supported()) throw new Error("This browser cannot run the downloaded voice.");
    const c = await cacheOpen(), total = FILES.reduce((n, f) => n + f[1], 0); let done = 0;
    note("downloading", "");
    try{
      for(const [p, size] of FILES){
        if(await c.match(url(p))){ done += size; if(onProgress) onProgress(done, total, p); continue; }
        const r = await W.fetch(url(p), {signal, mode: "cors"});
        if(!r.ok || !r.body) throw new Error("Download failed (" + r.status + ") for " + p);
        const reader = r.clone().body.getReader(); let got = 0;
        const keep = c.put(url(p), r);   // the copy for storage is read at the same time as the progress copy
        for(;;){ const {done: end, value} = await reader.read(); if(end) break; got += value.length; if(onProgress) onProgress(done + Math.min(got, size), total, p); }
        await keep; done += size;
      }
    }catch(e){ note("error", String(e && e.message || e)); throw e; }
    note("downloaded", "");
    return true;
  }
  async function remove(){ cancel(); engine = null; loading = null; live(false); try{ await W.caches.delete(CACHE); }catch(e){} note("idle", ""); }
  async function ortReady(){   // onnxruntime-web is part of the site (ort/), never from a CDN
    if(W.ort && W.ort.InferenceSession) return W.ort;
    await new Promise((res, rej) => { const s = W.document.createElement("script"); s.src = "ort/ort.wasm.min.js"; s.onload = res; s.onerror = () => rej(new Error("The voice engine files are missing from this copy of BibleChat.")); W.document.head.appendChild(s); });
    W.ort.env.wasm.wasmPaths = new URL("ort/", W.document.baseURI).href; W.ort.env.wasm.numThreads = 1;   // one thread: pages on GitHub cannot be cross-origin isolated
    return W.ort;
  }
  async function getBuf(c, p){ const r = await c.match(url(p)); if(!r) throw new Error("Missing file " + p); return await r.arrayBuffer(); }
  async function getJson(c, p){ const r = await c.match(url(p)); if(!r) throw new Error("Missing file " + p); return await r.json(); }
  /* build the four model sessions one after another, so only one big file is in memory at a time */
  function load(){
    if(engine) return Promise.resolve(engine);
    if(loading) return loading;
    loading = (async () => {
      note("loading", ""); live(true);
      const ort = await ortReady(), c = await cacheOpen();
      const cfg = await getJson(c, "onnx/tts.json"), indexer = await getJson(c, "onnx/unicode_indexer.json"), styles = {};
      for(const s of STYLES){ try{ styles[s] = parseStyle(await getJson(c, "voice_styles/" + s + ".json")); }catch(e){} }
      const sessions = {};
      for(const [k, p] of [["dp", "onnx/duration_predictor.onnx"], ["textEnc", "onnx/text_encoder.onnx"], ["vectorEst", "onnx/vector_estimator.onnx"], ["vocoder", "onnx/vocoder.onnx"]]){
        note("loading", p.split("/").pop());
        sessions[k] = await ort.InferenceSession.create(new Uint8Array(await getBuf(c, p)), {executionProviders: ["wasm"], graphOptimizationLevel: "all"});
      }
      engine = createEngine(ort, {cfg, indexer, sessions, styles}); note("ready", "");
      return engine;
    })().catch(e => { loading = null; engine = null; live(false); note("error", String(e && e.message || e)); throw e; });
    return loading;
  }

  /* ---------- settings ---------- */
  /* Crash guard: the voice needs a lot of memory, and an iPhone that runs out closes the page. "live" stays set while the
     voice is in memory and the page is in front; if it is still set when BibleChat opens, the page died, so the voice is
     turned off until the person turns it on again. */
  const live = on => store.set(KEY_LIVE, !!on);
  const enabled = () => store.get(KEY_ON, false) === true;
  const setEnabled = on => store.set(KEY_ON, !!on);
  const styleName = () => { const s = store.get(KEY_STYLE, "M1"); return STYLES.includes(s) ? s : "M1"; };
  const setStyle = s => { if(STYLES.includes(s)) store.set(KEY_STYLE, s); };
  const steps = () => { const n = store.get(KEY_STEPS, STEPS); return n === FAST_STEPS ? FAST_STEPS : STEPS; };   // 3 = faster, 5 = better, slower (the default)
  const setSteps = n => store.set(KEY_STEPS, n === FAST_STEPS ? FAST_STEPS : STEPS);

  /* ---------- making sound ahead of time ----------
     A session makes the sound for one piece of text, one chunk after another, in a single line (the phone does one
     thing at a time). 🔮 prefetch() starts the next verse while the current one is still playing, so there is no wait
     between verses on a phone that makes sound faster than it plays it. */
  let chain = Promise.resolve();
  const sessions = new Map();
  const skey = (text, lang, rate) => [styleName(), steps(), lang, rate.toFixed(2), text].join("|");
  const yieldFn = () => new Promise(res => setTimeout(res, 0));
  function notify(s){ const l = s.subs; s.subs = []; for(const f of l) try{ f(); }catch(e){} }
  function session(text, lang, rate){
    const k = skey(text, lang, rate); let s = sessions.get(k);
    if(s && !s.dead) return s;
    s = {k, parts: [], done: false, dead: false, failed: null, subs: []};
    sessions.set(k, s);
    for(const [kk, v] of sessions) if(sessions.size > 5 && v.done){ sessions.delete(kk); if(sessions.size <= 5) break; }   // keep only the latest few
    chain = chain.then(async () => {
      if(s.dead) return;
      try{
        await engine.synth(text, lang, styleName(), {steps: steps(), speed: SPEED * rate, yieldFn, cancelled: () => s.dead,
          onChunk: (w, last) => { s.parts.push(w); notify(s); }});
        if(!s.dead) s.done = true;
      }catch(e){ s.failed = e; }
      notify(s);
    });
    return s;
  }
  function prefetch(text, lang, rate){
    if(!enabled() || !engine) return;
    const l = langOf(lang); if(!l || !text) return;
    session(String(text), l, rate && rate > 0 ? rate : 1);
  }

  /* ---------- playing (route.js hands speak() calls here) ---------- */
  /* active = turned on AND the model is loaded AND the language is one the model can speak; otherwise the phone's own voice is used */
  const active = u => {
    if(rested || !enabled() || !langOf(u && u.lang)) return false;
    if(!engine){ wake(); return false; }
    return true;
  };
  let rested = false;   // the person chose the phone's own voice until the page is opened again
  const rest = () => { cancel(); rested = true; };
  /* The sound is played by ONE audio element, the way a music player does it, so it goes where the phone's music goes
     (Bluetooth speaker, car stereo). An iPhone lets an element start by itself only after it has played inside a tap once:
     unlock() does that (route.js calls it on every speak, the first of which comes from a tap). */
  let player = null, src = null, watch = null, lastTime = -1, still = 0, away = false;
  if(W.document && W.document.addEventListener) W.document.addEventListener("visibilitychange", () => { if(W.document.hidden) away = true; });
  const inTap = () => { const a = W.navigator && W.navigator.userActivation; return !a || a.isActive; };   // a new player only starts inside a tap
  function element(){
    if(!player){ player = new W.Audio(); if(player.setAttribute) player.setAttribute("playsinline", ""); }
    return player;
  }
  function free(){ if(src){ try{ W.URL.revokeObjectURL(src); }catch(e){} src = null; } }
  function dropPlayer(){ if(player) try{ player.onended = null; player.pause(); }catch(e){} player = null; free(); away = false; }
  /* sound samples -> a WAV file in memory (16-bit, one channel), with a little silence in front */
  function wavBlob(w, sr, pause){
    const lead = Math.round((pause || 0) * sr), n = lead + w.length, b = new ArrayBuffer(44 + 2 * n), d = new DataView(b);
    const s = (o, t) => { for(let i = 0; i < t.length; i++) d.setUint8(o + i, t.charCodeAt(i)); };
    s(0, "RIFF"); d.setUint32(4, 36 + 2 * n, true); s(8, "WAVE"); s(12, "fmt "); d.setUint32(16, 16, true);
    d.setUint16(20, 1, true); d.setUint16(22, 1, true); d.setUint32(24, sr, true); d.setUint32(28, 2 * sr, true);
    d.setUint16(32, 2, true); d.setUint16(34, 16, true); s(36, "data"); d.setUint32(40, 2 * n, true);
    for(let i = 0; i < w.length; i++) d.setInt16(44 + 2 * (lead + i), Math.round(Math.max(-1, Math.min(1, w[i])) * 32767), true);
    return new W.Blob([b], {type: "audio/wav"});
  }
  function play(samples, sr, pause, onEnd, onFail){
    const el = element(); free();
    src = W.URL.createObjectURL(wavBlob(samples, sr, pause));
    el.onended = onEnd; el.src = src;
    const p = el.play();
    // AbortError only means a newer sound or a stop took over
    if(p && p.catch) p.catch(e => { if(!e || e.name !== "AbortError") onFail(); });
  }
  function unlock(){
    if(playing || !enabled() || !W.Audio || !W.URL) return;
    try{ play(new Float32Array(800), 8000, 0, null, () => {}); }catch(e){}
  }
  /* Silence check: a sound is loaded but the player's clock stands still for 3 seconds */
  function check(){
    const it = playing;
    if(!it){ clearInterval(watch); watch = null; return; }
    if((W.document && W.document.hidden) || !it.sounding || !player){ still = 0; lastTime = -1; return; }
    still = player.currentTime === lastTime ? still + 1 : 0; lastTime = player.currentTime;
    if(still >= 3) stalled(it);
  }
  function stalled(it){
    cancel(); dropPlayer();
    try{ it.u.onerror && it.u.onerror({error: "sound-stalled"}); }catch(e){}
  }
  let queue = [], playing = null;
  const busy = () => queue.length > 0 || !!playing || [...sessions.values()].some(s => !s.done && !s.dead);
  function speak(u){
    const lang = langOf(u.lang) || "en", rate = u.rate && u.rate > 0 ? u.rate : 1;
    if(!watch){ still = 0; lastTime = -1; watch = setInterval(check, 1000); if(watch.unref) watch.unref(); }
    queue.push({u, s: session(String(u.text), lang, rate), i: 0, my: tok, sounding: false, ended: false});
    if(!playing) next();
  }
  function next(){
    const it = queue.shift();
    if(!it){ playing = null; return; }
    playing = it; it.my = tok; pump(it);
  }
  function finish(it, err){
    if(it.ended || it.my !== tok) return; it.ended = true;
    playing = null;
    try{ if(err) it.u.onerror && it.u.onerror({error: "synthesis-failed"}); else it.u.onend && it.u.onend({}); }catch(e){}
    next();
  }
  /* play the next chunk that is ready; when the last has played, the verse is over */
  function pump(it){
    if(it.ended || it.my !== tok || it.sounding) return;
    const s = it.s;
    if(it.i < s.parts.length){
      const w = s.parts[it.i]; it.sounding = true; still = 0; lastTime = -1;
      play(w, sampleRateOf(), it.i ? PAUSE_S : 0,
        () => { if(it.my !== tok) return; it.sounding = false; it.i++; pump(it); },
        () => { if(it.my === tok && !it.ended) stalled(it); });
      return;
    }
    if(s.failed){ finish(it, it.i === 0); return; }
    if(s.done){ finish(it, false); return; }
    s.subs.push(() => pump(it));
  }
  const sampleRateOf = () => (engine && engine.sampleRate) || 44100;
  function cancel(){
    tok++;
    if(playing && player) try{ player.onended = null; player.pause(); }catch(e){}
    queue = []; playing = null;
    // after time away the old player may stay silent: drop it, so the next tap on Listen or Resume makes a fresh one
    if(away && inTap()) dropPlayer();
    for(const [k, v] of sessions) if(!v.done){ v.dead = true; sessions.delete(k); }   // still being made: stop making it
  }
  /* a short test: says one sentence and reports how fast this phone made it */
  async function test(){
    unlock();   // while the tap still counts
    const t0 = Date.now(); await load();
    const t1 = Date.now(), r = await engine.synth("In the beginning God created the heaven and the earth.", "en", styleName(), {steps: steps(), yieldFn});
    const t2 = Date.now(), secs = r.wav.length / r.sampleRate;
    play(r.wav, r.sampleRate, 0, null, () => {});
    return {loadMs: t1 - t0, makeMs: t2 - t1, seconds: secs, speedX: secs / Math.max(0.001, (t2 - t1) / 1000)};   // speedX 1 = made exactly as fast as it plays
  }
  /* The voice is NOT loaded when the app opens (on an older iPhone that closed the page again and again). It is loaded the
     first time something is read aloud; the phone's own voice reads until it is ready. */
  let fetching = false;
  function wake(){
    if(engine || loading || fetching || !enabled() || !supported()) return;
    fetching = true;
    isInstalled().then(ok => ok ? load() : null).catch(() => {}).then(() => { fetching = false; });
  }
  let crashed = false;
  if(store.get(KEY_LIVE, false) === true){ crashed = true; setEnabled(false); live(false); }
  if(W.addEventListener) W.addEventListener("pagehide", () => live(false));
  if(W.document && W.document.addEventListener) W.document.addEventListener("visibilitychange", () => live(!W.document.hidden && !!(engine || loading)));
  return {STYLES, FILES, LANGS, REPO, REV, STEPS, FAST_STEPS, SPEED, preprocess, encode, chunk, langOf, createEngine, parseStyle, gaussian,
    supported, isInstalled, install, remove, load, enabled, setEnabled, styleName, setStyle, steps, setSteps, active, rest, busy, unlock, speak, cancel, prefetch, test, crashed: () => crashed,
    status: () => state, onStatus: f => listeners.push(f), ready: () => !!engine,
    _setEngine: e => { engine = e; }};   // _setEngine: for the tests only
})();
if(typeof module !== "undefined") module.exports = BCNeural;
