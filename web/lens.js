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
  const SURE = .5, GAP = .15, WEAK = .2, DONE = .85, MERGE_AT = .6;   // MERGE_AT: a piece must score 60% of the best to be joined to it   // DONE: so clear that no other Bible needs searching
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
  /* the photo's words, kept only when the reader is fairly sure of them: a tiny word (the little cross-reference letters,
     a footnote mark), a single stray letter and a shaky guess are left out before matching. Without word data, the plain text */
  const MIN_CONF = 45, MIN_HEIGHT = .5, MIN_KEPT = .4;
  function readable(data){
    const raw = (data && data.text) || "", blocks = data && data.blocks;
    if(!Array.isArray(blocks)) return raw;
    const lines = [];
    for(const b of blocks) for(const p of (b.paragraphs || [])) for(const l of (p.lines || [])) if(l.words && l.words.length) lines.push(l.words);
    const hs = [].concat(...lines).map(w => w.bbox ? w.bbox.y1 - w.bbox.y0 : 0).filter(h => h > 0).sort((a, b) => a - b);
    const med = hs.length ? hs[hs.length >> 1] : 0;
    const keep = w => {
      const t = String(w.text || "").trim(); if(!t) return false;
      if(typeof w.confidence === "number" && w.confidence < MIN_CONF) return false;
      if(med && w.bbox && w.bbox.y1 - w.bbox.y0 < med * MIN_HEIGHT) return false;
      const letters = t.replace(/[^\p{L}]/gu, "");
      if(letters.length === 1 && t.length <= 2 && !/^[aAiIoO]$/.test(letters)) return false;
      return true;
    };
    let total = 0, kept = 0;
    const text = lines.map(l => l.filter(w => { total++; const k = keep(w); if(k) kept++; return k; }).map(w => String(w.text).trim()).join(" ")).join("\n");
    return kept >= 4 && kept >= total * MIN_KEPT ? text : raw;   // if nearly everything would go, trust the plain text instead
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
    r = {id, bible, flat, idx: S.Smart.makeIndex(flat), grams: new Map(), ws: new Map()};
    ready.set(id, r); return r;
  }
  function vgrams(r, i){ let g = r.grams.get(i); if(!g){ g = grams(words(clean(r.flat[i].t)), 3); r.grams.set(i, g); } return g; }
  /* the content words of one verse (cut-off lines break word runs but not single words, so these hold the match up) */
  function vwords(r, i){ let g = r.ws.get(i); if(!g){ g = new Set(S.tokenize(clean(r.flat[i].t))); r.ws.set(i, g); } return g; }
  const WORD_W = .75;        // a verse's single words count a little less than its word runs
  const WORD_MIN = 7;        // ...and only for a verse with at least 7 content words: a short verse (1 John 4:8) would otherwise fit any long photo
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
    const pw = new Set(S.tokenize(text));
    const fit = j => { const t = contained(vgrams(r, j), photo), w = vwords(r, j); return w.size >= WORD_MIN ? Math.max(t, WORD_W * contained(w, pw)) : t; };
    const hits = S.Smart.wordSearch(r.idx, r.flat, rare.join(" "), CANDIDATES), out = [];
    for(const i of hits){
      const core = fit(i); if(core < .15) continue;
      // the printed paragraph: the neighbours in the same chapter whose words are on the photo too. A neighbour that only
      // repeats words already explained (John 3:15 says much of 3:16) is not added
      let lo = i, hi = i; const all = new Set(vgrams(r, i));
      const same = j => j >= 0 && j < r.flat.length && r.flat[j].b === r.flat[i].b && r.flat[j].c === r.flat[i].c;
      const adds = j => { const g = vgrams(r, j), w = vwords(r, j); if(!g.size) return false; let n = 0, m = 0;
        for(const x of g) if(photo.has(x) && !all.has(x)) n++;
        for(const x of w) if(pw.has(x) && !allw.has(x)) m++;
        return Math.max(n / g.size, w.size >= WORD_MIN ? WORD_W * m / w.size : 0) >= IN_PASSAGE; };
      const allw = new Set(vwords(r, i));
      const take = j => { for(const x of vgrams(r, j)) all.add(x); for(const x of vwords(r, j)) allw.add(x); };
      while(i - lo < 8 && same(lo - 1) && adds(lo - 1)){ lo--; take(lo); }
      while(hi - i < 8 && same(hi + 1) && adds(hi + 1)){ hi++; take(hi); }
      let sum = 0;
      for(let j = lo; j <= hi; j++) sum += fit(j);
      let cov = 0; for(const g of photo) if(all.has(g)) cov++;
      let wcov = 0; for(const x of pw) if(allw.has(x)) wcov++;
      const score = .6 * sum / (hi - lo + 1) + .4 * Math.max(cov / Math.max(photo.size, 1), WORD_W * wcov / Math.max(pw.size, 1));
      out.push({bible: r.id, book: r.flat[i].b, ch: r.flat[i].c, v1: r.flat[lo].v, v2: r.flat[hi].v, core: r.flat[i].v, score});
    }
    return out;
  }

  /* one printed page often matches two or three pieces of the same passage (Matthew 7:7-9 and 7:11-13 for a page that holds
     7:7-13, when clipped lines hide the words in between). Strong pieces of the same chapter that touch or nearly touch
     are joined into one passage, so the page is found as a whole and its first verse is not lost */
  function mergeNeighbours(best){
    for(let again = true; again;){
      again = false;
      const top = best[0]; if(!top) return;
      for(let k = 1; k < best.length; k++){
        const b = best[k];
        if(b.bible !== top.bible || b.book !== top.book || b.ch !== top.ch) continue;
        if(b.score < top.score * MERGE_AT || b.v1 > top.v2 + 2 || top.v1 > b.v2 + 2) continue;
        top.v1 = Math.min(top.v1, b.v1); top.v2 = Math.max(top.v2, b.v2); top.core = top.v1;
        top.score = Math.min(1, top.score + .5 * b.score);
        best.splice(k, 1); again = true; break;
      }
    }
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
    mergeNeighbours(best);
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
  /* 💡 the tips, before the camera opens the first time. "Do not show this again" is remembered on the phone only.
     The small Tips link on Home brings them back at any time (then OK just closes them). */
  const TIPS_HIDE = "lensTipsHide";
  const TIPS = ["Hold the phone level and steady.", "Press the page flat.", "Fill the frame with just one column of text.",
    "Keep every line inside the frame.", "Use good light."];
  const tipsHidden = () => { try{ return !!(A && A.store && A.store.get(TIPS_HIDE, false)); }catch(e){ return false; } };
  function tips(then){
    sheet(`<p><b>${T("💡 Tips for a good photo")}</b></p>
      <ul class="lens-tips">${TIPS.map(x => `<li>${T(x)}</li>`).join("")}</ul>
      <label class="lens-nomore"><input type="checkbox" id="lensTipsNo"> ${T("Do not show this again")}</label>
      <p><button class="btn primary" data-tipsok>${T("OK")}</button></p>`);
    el.body.querySelector("[data-tipsok]").onclick = () => {
      const no = el.body.querySelector("#lensTipsNo");
      if(no && no.checked && A && A.store) A.store.set(TIPS_HIDE, true);
      close();
      if(then) then();
    };
  }
  function start(capture){ if(tipsHidden()) pick(capture); else tips(() => pick(capture)); }   // the OK tap is the tap the phone needs to open the camera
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
  /* the framing step: the photo is shown with a gold box; drag the box or its round handles around just the column of text
     (leaving out side columns of cross-references), then read only what is inside */
  const clamp = (x, lo, hi) => Math.min(Math.max(x, lo), hi);
  async function frame(file){
    let cv;
    try{ cv = await shrink(file); }catch(e){ return run(file, false); }
    sheet(`<p>${T("Move the gold box so it holds only the lines you want read. Leave out side columns and notes.")}</p>
      <div class="lens-fr"><div class="lens-box"><i data-h="tl"></i><i data-h="tr"></i><i data-h="bl"></i><i data-h="br"></i><i data-h="l"></i><i data-h="r"></i></div></div>
      <button class="btn primary" data-readbox>${T("✅ Read the text in the box")}</button> <button class="btn" data-readall>${T("Read the whole photo")}</button> <button class="btn" data-again>${T("📷 Try again")}</button>`);
    const holder = el.body.querySelector(".lens-fr"), box = holder.querySelector(".lens-box");
    cv.style.cssText = "display:block;max-width:100%;max-height:48vh;width:auto;height:auto"; holder.insertBefore(cv, box);
    let b = {x0: .08, y0: .05, x1: .92, y1: .95}, drag = null;
    const draw = () => { box.style.left = b.x0 * 100 + "%"; box.style.top = b.y0 * 100 + "%"; box.style.width = (b.x1 - b.x0) * 100 + "%"; box.style.height = (b.y1 - b.y0) * 100 + "%"; };
    draw();
    box.addEventListener("pointerdown", e => { drag = {h: (e.target.dataset && e.target.dataset.h) || "move", x: e.clientX, y: e.clientY, b: Object.assign({}, b), r: holder.getBoundingClientRect()}; try{ box.setPointerCapture(e.pointerId); }catch(x){} e.preventDefault(); });
    box.addEventListener("pointermove", e => {
      if(!drag) return;
      const dx = (e.clientX - drag.x) / drag.r.width, dy = (e.clientY - drag.y) / drag.r.height, o = drag.b, MIN = .15, n = Object.assign({}, o);
      if(drag.h === "move"){ const w = o.x1 - o.x0, h = o.y1 - o.y0; n.x0 = clamp(o.x0 + dx, 0, 1 - w); n.x1 = n.x0 + w; n.y0 = clamp(o.y0 + dy, 0, 1 - h); n.y1 = n.y0 + h; }
      else {
        if(drag.h.includes("l")) n.x0 = clamp(o.x0 + dx, 0, o.x1 - MIN);
        if(drag.h.includes("r")) n.x1 = clamp(o.x1 + dx, o.x0 + MIN, 1);
        if(drag.h.includes("t")) n.y0 = clamp(o.y0 + dy, 0, o.y1 - MIN);
        if(drag.h.includes("b")) n.y1 = clamp(o.y1 + dy, o.y0 + MIN, 1);
      }
      b = n; draw();
    });
    box.addEventListener("pointerup", () => { drag = null; }); box.addEventListener("pointercancel", () => { drag = null; });
    el.body.querySelector("[data-readall]").onclick = () => { el.last = ""; run(cv, false); };
    el.body.querySelector("[data-readbox]").onclick = () => {
      const sx = Math.round(b.x0 * cv.width), sy = Math.round(b.y0 * cv.height), sw = Math.max(20, Math.round((b.x1 - b.x0) * cv.width)), sh = Math.max(20, Math.round((b.y1 - b.y0) * cv.height));
      const c = document.createElement("canvas"); c.width = sw; c.height = sh; c.getContext("2d").drawImage(cv, sx, sy, sw, sh, 0, 0, sw, sh);
      el.last = ""; run(c, false);
    };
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
        const r = await w.recognize(file.getContext ? file : await shrink(file), {}, {text: true, blocks: true});
        text = el.last = readable(r && r.data);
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
    el.btn.onclick = () => start(true);
    if(el.big) el.big.onclick = () => start(true);   // the big round button on Home does the same as the small one
    el.alt.onclick = e => { e.preventDefault(); start(false); };
    if(el.tips) el.tips.onclick = e => { e.preventDefault(); tips(null); };
    el.camera.onchange = el.library.onchange = e => { const f = e.target.files && e.target.files[0]; e.target.value = ""; if(f){ el.last = ""; frame(f); } };   // emptied, so the same photo can be chosen again
    el.close.onclick = close;
    el.sheet.addEventListener("click", e => {
      if(e.target === el.sheet) close();
      if(e.target.closest("[data-again]")){ close(); pick(true); }
      if(e.target.closest("[data-more]")) run(null, true);
    });
  }
  return {mount, match, clean, readable, byMeaning, prepare, close, tips, TIPS};
})();
if(typeof module !== "undefined") module.exports = {BCLens};
