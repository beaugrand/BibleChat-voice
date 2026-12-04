/* BibleChat 📷 Bible Lens: photograph a printed Bible page; BibleChat finds the verse, opens it and reads it aloud.

   How it works:
   1. "📷 Bible Lens" on Home opens the phone's rear camera (or "pick a photo" opens the photo library).
   2. The words on the photo are read ON THE PHONE by Tesseract.js (the Tesseract engine in WebAssembly). Its files are
      part of this site (ocr/, put there by web/build_ocr.py from pinned, checked npm packages), so nothing is fetched
      from any other server. The photo and its words never leave the phone.
   3. The words are matched to a verse (match() below): the rare words of the photo are searched first in every English
      Bible that is on this phone; then the few verses found are compared word run by word run (3 words at a time).
      When the printed translation is not one of BibleChat's, the app's own 3-in-1 search (words, the Hebrew/Greek
      Strong's words behind them, and meaning) finds the verse instead, and the screen says it is a close match.
   4. One clear winner: the Bible opens at that verse, highlighted, and Listen reads it (and the rest of the printed
      paragraph). Not sure: the two best choices are shown and the person taps the right one.

   Scripture first: what is shown and spoken is always the verse text of a Bible in the app, never the words read from
   the photo. index.html hands this file a small adapter (BCLens.mount). tests/test_lens.py runs match() in Node. */
"use strict";
const BCLens = (() => {
  const W = typeof window !== "undefined" ? window : globalThis;
  const S = typeof Smart !== "undefined" ? {Smart, tokenize} : require("./smart.js");
  const T = x => (typeof tr === "function" ? tr(x) : x);
  const RARE = 10;           // the rarest words of the photo that are searched first
  const CANDIDATES = 25;     // verses per Bible that get the close comparison
  const IN_PASSAGE = .4;     // a neighbouring verse is part of the printed paragraph when 40% of its word runs are on the photo
  const SURE = .5, GAP = .15, WEAK = .2, DONE = .85;   // DONE: so clear that no other Bible needs searching
  const MAX_PIXELS = 2000;   // a 12-megapixel photo is shrunk to 2000 pixels on its long side: faster, and reads as well

  /* ---------- 1. the text from the photo, cleaned ---------- */
  function clean(raw){
    return String(raw || "")
      .replace(/­/g, "")
      .replace(/(\p{L})[-‐‑]\s*\n\s*(\p{L})/gu, "$1$2")   // a word broken over two lines: "for-\ngiven" -> "forgiven"
      .replace(/[’‘`]/g, "'")
      .toLowerCase()
      .replace(/\d+/g, " ")                                // verse and chapter numbers, page numbers
      .replace(/[^\p{L}'\s]/gu, " ")
      .replace(/\s+/g, " ").trim();
  }
  const words = t => S.tokenize(t, true);
  function grams(ts, n){ const g = new Set(); for(let i = 0; i + n <= ts.length; i++) g.add(ts.slice(i, i + n).join(" ")); return g; }

  /* ---------- 2. a Bible ready to search: its verses and its word index (made once, then kept) ---------- */
  const ready = new Map();
  function prepare(id, bible){
    let r = ready.get(id);
    if(r && r.bible === bible) return r;
    const flat = [];
    for(const bk of bible.books) for(const [c, vs] of bk.c) for(const [v, t] of vs) flat.push({b: bk.n, c, v, t});
    r = {id, bible, flat, idx: S.Smart.makeIndex(flat), grams: new Map()};
    ready.set(id, r); return r;
  }
  function vgrams(r, i){ let g = r.grams.get(i); if(!g){ g = grams(words(clean(r.flat[i].t)), 3); r.grams.set(i, g); } return g; }
  function contained(g, photo){ if(!g.size) return 0; let n = 0; for(const x of g) if(photo.has(x)) n++; return n / g.size; }

  /* rare words first: the photo's words this Bible knows, rarest first ("Melchizedek" before "said"); words the Bible
     does not have at all are reading errors and are left out */
  function rareWords(r, text){
    const n = r.idx.n, out = [];
    for(const w of new Set(S.tokenize(text))){ const p = r.idx.post.get(w); if(p) out.push([w, p.length]); }
    out.sort((a, b) => a[1] - b[1] || (a[0] < b[0] ? -1 : 1));
    return out.slice(0, RARE).filter(x => x[1] < n * .2).map(x => x[0]);
  }

  /* ---------- 3. the close comparison, on the few verses the rare words found ---------- */
  function matchIn(r, text, photo){
    const rare = rareWords(r, text); if(!rare.length) return [];
    const hits = S.Smart.wordSearch(r.idx, r.flat, rare.join(" "), CANDIDATES), out = [];
    for(const i of hits){
      const core = contained(vgrams(r, i), photo); if(core < .15) continue;
      // the printed paragraph: the neighbours in the same chapter whose words are on the photo too. A neighbour that only
      // repeats words already explained (John 3:15 says much of 3:16) is not added
      let lo = i, hi = i; const all = new Set(vgrams(r, i));
      const same = j => j >= 0 && j < r.flat.length && r.flat[j].b === r.flat[i].b && r.flat[j].c === r.flat[i].c;
      const adds = j => { const g = vgrams(r, j); if(!g.size) return false; let n = 0; for(const x of g) if(photo.has(x) && !all.has(x)) n++; return n / g.size >= IN_PASSAGE; };
      const take = j => { for(const x of vgrams(r, j)) all.add(x); };
      while(i - lo < 8 && same(lo - 1) && adds(lo - 1)){ lo--; take(lo); }
      while(hi - i < 8 && same(hi + 1) && adds(hi + 1)){ hi++; take(hi); }
      let sum = 0;
      for(let j = lo; j <= hi; j++) sum += contained(vgrams(r, j), photo);
      let cov = 0; for(const g of photo) if(all.has(g)) cov++;
      const score = .6 * sum / (hi - lo + 1) + .4 * cov / Math.max(photo.size, 1);
      out.push({bible: r.id, book: r.flat[i].b, ch: r.flat[i].c, v1: r.flat[lo].v, v2: r.flat[hi].v, core: r.flat[i].v, score});
    }
    return out;
  }

  /* all Bibles together. The same place found in two Bibles counts once, with the better score; the open Bible is used
     when it is (nearly) as good, so Hans hears the Bible he reads. Returns {sure, choices, kind: "words"} */
  function match(text, sources, opts){
    opts = opts || {};
    const c = clean(text), photo = grams(words(c), 3);
    if(S.tokenize(c).length < 4 || photo.size < 3) return {sure: false, choices: [], kind: "none", tooShort: true};
    let found = [];
    for(const r of sources) found = found.concat(matchIn(r, c, photo));
    found.sort((a, b) => b.score - a.score);
    const best = [];
    for(const f of found){
      const twin = best.find(x => x.book === f.book && x.ch === f.ch && f.v1 <= x.v2 && x.v1 <= f.v2);
      if(!twin){ best.push(f); continue; }
      if(f.bible === opts.open && twin.bible !== opts.open && twin.score - f.score <= .05) Object.assign(twin, f, {score: twin.score});
    }
    const top = best[0];
    if(!top || top.score < WEAK) return {sure: false, choices: best.slice(0, 2), kind: "weak"};
    const sure = top.score >= SURE && (!best[1] || best[1].score <= top.score - GAP);
    return {sure, choices: sure ? [top] : best.slice(0, 2), kind: "words"};
  }

  /* ---------- 4. another translation: the app's own 3-in-1 search (Smart.blend: words, the Hebrew/Greek Strong's words
     behind the photo's words, and meaning) finds the verse a different wording speaks of. Always a "close match" ---------- */
  async function byMeaning(text, sources, opts){
    const r = sources.find(x => x.id === opts.open) || sources[0]; if(!r) return [];
    try{   // the meaning model (46 MB, kept on the phone after the first English search); without it, words and Strong's still work
      if(!S.Smart.meaningReady() && opts.meaning !== false) await Promise.race([S.Smart.loadMeaning(), new Promise(ok => setTimeout(ok, 20000))]);
    }catch(e){}
    let found = [];
    try{ found = await S.Smart.blend(clean(text), {flat: r.flat, ix: r.idx, english: true}, 2); }catch(e){ return []; }
    return found.map(f => { const x = r.flat[f.i]; return {bible: r.id, book: x.b, ch: x.c, v1: x.v, v2: x.v, core: x.v, score: f.score, close: true, why: f.why}; });
  }

  /* ---------- reading the photo on the phone (Tesseract.js from this site's own ocr/ folder) ---------- */
  let worker = null, idle = null;
  function loadScript(src){
    return new Promise((ok, no) => { if(W.Tesseract) return ok(); const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = () => no(new Error("ocr")); document.head.appendChild(s); });
  }
  async function getWorker(base){
    clearTimeout(idle);
    if(!worker){
      await loadScript(base + "tesseract.min.js");
      const abs = u => new URL(u, location.href).href;
      worker = await W.Tesseract.createWorker("eng", 1, {   // 1 = LSTM only: the smaller, better engine
        workerPath: abs(base + "worker.min.js"), corePath: abs(base + "core"), langPath: abs(base + "lang"),
        workerBlobURL: false,   // the reader starts from this site's own file, so the service worker keeps it for offline use
        cacheMethod: "none"     // the service worker keeps the language file; no second copy
      });
    }
    idle = setTimeout(stopWorker, 180000);   // 3 minutes unused: give the memory back
    return worker;
  }
  function stopWorker(){ const w = worker; worker = null; if(w) w.terminate().catch(() => {}); }
  async function shrink(file){
    const img = await createImageBitmap(file);
    const k = Math.min(1, MAX_PIXELS / Math.max(img.width, img.height));
    const cv = document.createElement("canvas"); cv.width = Math.round(img.width * k); cv.height = Math.round(img.height * k);
    cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height); if(img.close) img.close();
    return cv;
  }

  /* ---------- the screen ---------- */
  let A = null, el = {}, busy = false;
  function sheet(html){ el.body.innerHTML = html; el.sheet.hidden = false; }
  function close(){ el.sheet.hidden = true; }
  const ref = c => A.bookName(c.book) + " " + c.ch + ":" + c.v1 + (c.v2 > c.v1 ? "–" + c.v2 : "");
  function unlockSpeech(){   // a phone only lets a page speak after a tap: say nothing now, so the verse can be read later
    try{ if("speechSynthesis" in W){ const u = new SpeechSynthesisUtterance(""); u.volume = 0; speechSynthesis.speak(u); } }catch(e){}
  }
  function pick(capture){ unlockSpeech(); A.stopOthers(); (capture ? el.camera : el.library).value = ""; (capture ? el.camera : el.library).click(); }
  async function choose(c){ close(); await A.open(c); }
  async function show(res, opts){
    const cs = res.choices;
    if(res.sure && cs.length === 1) return choose(cs[0]);
    if(!cs.length){
      sheet(`<p>${T(res.tooShort ? "I couldn't read enough words on the photo." : "I couldn't find this passage in the Bibles on this phone.")}</p>
        <p class="muted">${T("Hold the phone straight over one paragraph, in good light, and try again.")}</p>
        ${opts.more ? `<button class="btn" data-more>${T("🔎 Also search the other English Bibles")} (${opts.more})</button> ` : ""}<button class="btn primary" data-again>${T("📷 Try again")}</button>`);
      return;
    }
    const close_ = cs.some(c => c.close);
    const texts = await Promise.all(cs.map(c => A.verseText(c).catch(() => "")));
    sheet(`<p>${T(close_ ? "A close match, not word for word: the photo seems to be another translation. Tap the right passage:" : cs.length > 1 ? "Two passages fit. Tap the right one:" : "This is the closest passage I found. Is it right?")}</p>
      ${cs.map((c, i) => `<button class="lens-pick" data-i="${i}"><b>${A.esc(ref(c))}</b> <small>${A.esc(A.bibleAbbr(c.bible))}</small><span>${A.esc(texts[i])}</span></button>`).join("")}
      ${opts.more ? `<button class="btn" data-more>${T("🔎 Also search the other English Bibles")} (${opts.more})</button> ` : ""}<button class="btn" data-again>${T("📷 Try again")}</button>`);
    el.body.querySelectorAll(".lens-pick").forEach(b => b.onclick = () => choose(cs[+b.dataset.i]));
  }
  async function run(file, all){
    if(busy) return; busy = true;
    const say = m => sheet(`<p class="lens-wait">${T(m)}</p>`);
    try{
      let text = el.last && all ? el.last : "";
      if(!text){
        say("📖 Reading the page…");
        let w;
        try{ w = await getWorker(A.base); }catch(e){ sheet(`<p>${T("Bible Lens could not start on this phone. The first time, it needs the internet once to get its reading files (about 7 MB); after that it works offline.")}</p>`); return; }
        const r = await w.recognize(await shrink(file));
        text = el.last = (r && r.data && r.data.text) || "";
      }
      say("🔎 Finding the verse…");
      // the open Bible first, then the others; a near-perfect match in the open Bible needs no other Bible
      const ids = await A.sources(!!all), sources = [];
      let res = null;
      for(const id of ids){
        try{ sources.push(prepare(id, await A.loadBible(id))); }catch(e){ continue; }
        await new Promise(ok => setTimeout(ok, 0));   // let the screen breathe between Bibles
        res = match(text, sources, {open: A.openBible()});
        if(res.tooShort || (res.sure && res.choices[0].score >= DONE)) break;
      }
      res = res || {sure: false, choices: [], kind: "none"};
      if(!res.sure && (!res.choices.length || res.kind === "weak")){
        const m = await byMeaning(text, sources, {open: A.openBible()});
        if(m.length) res = {sure: false, choices: m, kind: "meaning"};
      }
      await show(res, {more: all ? 0 : await A.moreCount()});
    }catch(e){
      sheet(`<p>${T("Something went wrong while reading the photo. Please try again.")}</p>`);
    }finally{ busy = false; }
  }
  function mount(adapter, els){
    A = adapter; el = els;
    if(!el.btn) return;
    if(!("createImageBitmap" in W) || typeof WebAssembly !== "object"){ el.row.hidden = true; if(el.big) el.big.hidden = true; return; }
    el.btn.onclick = () => pick(true);
    if(el.big) el.big.onclick = () => pick(true);   // the big round button on Home does the same as the small one
    el.alt.onclick = e => { e.preventDefault(); pick(false); };
    el.camera.onchange = el.library.onchange = e => { const f = e.target.files && e.target.files[0]; e.target.value = ""; if(f){ el.last = ""; run(f, false); } };   // emptied, so the same photo can be chosen again
    el.close.onclick = close;
    el.sheet.addEventListener("click", e => {
      if(e.target === el.sheet) close();
      if(e.target.closest("[data-again]")){ close(); pick(true); }
      if(e.target.closest("[data-more]")) run(null, true);
    });
  }
  return {mount, match, clean, byMeaning, prepare, close};
})();
if(typeof module !== "undefined") module.exports = {BCLens};
