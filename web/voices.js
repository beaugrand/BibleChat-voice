/* BibleChat 🗣 Choose a voice (the phone version).

   Every place that reads aloud asks index.html's pickVoice(), and pickVoice() asks BCVoices.pick():
   Listen, 🙏 Prayers, 📜 Study Paths, 🎙 Tap and talk, 🎧 guided study and 📷 Bible Lens.

   How a voice is chosen:
   1. The voice the person chose in "Choose a voice" for that language (saved on this phone, one per language,
      so an English choice never reads a German Bible).
   2. Otherwise the best voice the device has in that language: Premium first, then Enhanced (Apple's downloaded
      voices), then the region that matches (en-US for an en-US Bible), then the device's default voice.
      Apple's joke voices (Bells, Zarvox, the Eloquence voices and so on) come last.

   The sheet lists every voice the browser hands to the page, with a Preview button beside each, and the full raw
   list (name, language, voiceURI) to copy, because Safari may not give web pages every voice installed in iPhone
   Settings. tests/test_voices.py runs the choosing rules in Node. */
"use strict";
const BCVoices = (() => {
  const KEY = "voicePick";   // {"en": voiceURI, "de": voiceURI, ...}
  const W = typeof window !== "undefined" ? window : globalThis;
  const T = x => (typeof tr === "function" ? tr(x) : x);
  const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const norm = x => (x || "").toLowerCase().replace(/_/g, "-");
  const base = lang => { const b = norm(lang).split("-")[0]; return b === "no" || b === "nn" ? "nb" : b === "tl" ? "fil" : b; };
  const NOVELTY = /^(albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox|deranged|hysterical|pipe organ|junior|ralph|fred|kathy|eddy|flo|grandma|grandpa|reed|rocko|sandy|shelley)\b/i;
  const SAMPLE = {
    en: "In the beginning God created the heaven and the earth.",
    de: "Im Anfang schuf Gott Himmel und Erde.",
    es: "En el principio creó Dios los cielos y la tierra.",
    fr: "Au commencement, Dieu créa les cieux et la terre.",
    pt: "No princípio criou Deus os céus e a terra.",
    it: "Nel principio Iddio creò il cielo e la terra.",
    nl: "In den beginne schiep God den hemel en de aarde.",
    ru: "В начале сотворил Бог небо и землю.",
    zh: "起初，神创造天地。",
    ko: "태초에 하나님이 천지를 창조하시니라."
  };
  let A = null, el = {}, shown = null;   // shown: the language the list is filtered to ("" = all)

  /* Premium 3, Enhanced or neural 2, ordinary 0, joke voices -1 */
  function quality(v){
    const s = ((v && v.name) || "") + " " + ((v && v.voiceURI) || "");
    if(/premium/i.test(s)) return 3;
    if(/enhanced|neural|natural/i.test(s)) return 2;
    if(/com\.apple\.(speech\.synthesis\.voice|eloquence)\./i.test(s) || NOVELTY.test((v && v.name) || "")) return -1;
    return 0;
  }
  function label(v){ const q = quality(v); return q === 3 ? "Premium" : q === 2 ? "Enhanced" : ""; }
  function sameLang(voices, lang){
    const b = base(lang);
    return (voices || []).filter(v => base(v.lang) === b);
  }
  function ranked(voices, lang){
    const want = norm(lang), tw = want === "zh-tw";
    const score = v => quality(v) * 100 + (norm(v.lang) === want ? 10 : 0) + (tw && /tw|hk|hant/.test(norm(v.lang)) ? 10 : 0)
      + (v.default ? 2 : 0) + (v.localService !== false ? 1 : 0);
    return sameLang(voices, lang).map((v, i) => [v, score(v), i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).map(x => x[0]);
  }
  function find(voices, id){ return (voices || []).find(v => v.voiceURI === id) || (voices || []).find(v => v.name === id) || null; }
  /* the voice to read `lang` with: the person's choice for that language if the device still has it, else the best one */
  function pick(voices, lang, chosen){
    const id = chosen && chosen[base(lang)];
    const c = id ? find(voices, id) : null;
    if(c && base(c.lang) === base(lang)) return c;
    return ranked(voices, lang)[0] || null;
  }

  /* ---------- the sheet ---------- */
  const voices = () => { try{ return (A && A.voices ? A.voices() : W.speechSynthesis.getVoices()) || []; }catch(e){ return []; } };
  const chosen = () => (A && A.store ? A.store.get(KEY, {}) : {}) || {};
  function choose(lang, id){
    const c = Object.assign({}, chosen());
    if(id) c[base(lang)] = id; else delete c[base(lang)];
    A.store.set(KEY, c);
  }
  function rawList(vs){
    return vs.map((v, i) => `${i + 1}. ${v.name} | ${v.lang} | ${v.voiceURI}${v.default ? " | default" : ""}${v.localService === false ? " | online" : ""}`).join("\n");
  }
  function langName(code){
    try{ return new Intl.DisplayNames([typeof UI_LANG === "string" ? UI_LANG : "en"], {type: "language"}).of(code) || code; }catch(e){ return code; }
  }
  function render(){
    if(!el.sheet || el.sheet.hidden) return;
    const vs = voices(), bl = base(A.bibleLang());
    if(shown === null) shown = bl;
    const langs = [...new Set(vs.map(v => base(v.lang)))].sort((a, b) => (b === bl) - (a === bl) || langName(a).localeCompare(langName(b)));
    if(!langs.includes(shown) && shown !== "") langs.unshift(shown);
    el.lang.innerHTML = langs.map(l => `<option value="${esc(l)}"${l === shown ? " selected" : ""}>${esc(langName(l))}${l === bl ? " · " + esc(T("this Bible")) : ""}</option>`).join("")
      + `<option value=""${shown === "" ? " selected" : ""}>${esc(T("All languages"))}</option>`;
    const auto = l => pick(vs, l, {}), mine = chosen();
    const row = (v, l) => {
      const on = mine[l] ? mine[l] === v.voiceURI : false, q = label(v);
      return `<div class="vcRow"><label><input type="radio" name="vc-${esc(l)}" data-l="${esc(l)}" data-id="${esc(v.voiceURI)}"${on ? " checked" : ""}>
        <span class="vcName">${esc(v.name)}</span> <small class="vcLang">${esc(v.lang)}</small>${q ? ` <b class="vcQ">${esc(T(q))}</b>` : ""}${v.localService === false ? ` <small>${esc(T("online"))}</small>` : ""}</label>
        <button class="btn vcPlay" data-id="${esc(v.voiceURI)}">▶ ${esc(T("Preview"))}</button></div>`;
    };
    const group = l => {
      const list = ranked(vs, l), best = auto(l);
      return (shown === "" ? `<h3 class="vcH">${esc(langName(l))}</h3>` : "")
        + `<div class="vcRow"><label><input type="radio" name="vc-${esc(l)}" data-l="${esc(l)}" data-id=""${mine[l] ? "" : " checked"}>
          <span>${esc(T("Automatic: the best voice"))}</span>${best ? ` <small class="vcName">(${esc(best.name)})</small>` : ""}</label>
          ${best ? `<button class="btn vcPlay" data-id="${esc(best.voiceURI)}">▶ ${esc(T("Preview"))}</button>` : ""}</div>`
        + (list.length ? list.map(v => row(v, l)).join("") : `<p class="small">${esc(T("This device has no voice for this language yet."))}</p>`);
    };
    el.list.innerHTML = (shown === "" ? langs : [shown]).map(group).join("");
    el.count.textContent = String(vs.length);
    el.raw.textContent = vs.length ? rawList(vs) : T("The browser has not handed over any voices yet. Close this and open it again in a moment.");
    if(A.where) el.where.textContent = A.where(langName(shown || bl));
  }
  function sample(v){
    const own = A.sample ? A.sample(v.lang) : "";
    return own || SAMPLE[base(v.lang)] || v.name;
  }
  function preview(id){
    const v = find(voices(), id); if(!v) return;
    if(A.stopOthers) A.stopOthers();
    try{
      W.speechSynthesis.cancel();
      const u = new W.SpeechSynthesisUtterance(sample(v)); u.lang = v.lang; u.voice = v; u.rate = .95;
      try{ if(W.navigator.audioSession) W.navigator.audioSession.type = "playback"; }catch(e){}
      W.speechSynthesis.speak(u);
    }catch(e){}
  }
  function open(){
    if(!el.sheet) return;
    shown = null; el.sheet.hidden = false; render();
    try{ console.log("BibleChat: voices from the browser (" + voices().length + ")\n" + rawList(voices())); }catch(e){}
  }
  function close(){ if(el.sheet) el.sheet.hidden = true; try{ W.speechSynthesis.cancel(); }catch(e){} }

  function mount(adapter, elements){
    A = adapter; el = elements || {};
    if(!el.sheet) return;
    el.close.onclick = close;
    el.sheet.addEventListener("click", e => { if(e.target === el.sheet) close(); });
    el.lang.onchange = () => { shown = el.lang.value; render(); };
    el.list.addEventListener("click", e => { const b = e.target.closest(".vcPlay"); if(b){ e.preventDefault(); preview(b.dataset.id); } });
    el.list.addEventListener("change", e => {
      const r = e.target.closest("input[type=radio]"); if(!r) return;
      choose(r.dataset.l, r.dataset.id); if(r.dataset.id) preview(r.dataset.id);
      if(A.toast) A.toast(T("Voice saved on this phone"));
    });
    el.copy.onclick = () => {
      const t = rawList(voices());
      try{ navigator.clipboard.writeText(t).then(() => A.toast && A.toast(T("Copied"))); }catch(e){}
    };
    try{ W.speechSynthesis.addEventListener("voiceschanged", render); }catch(e){}
  }
  return {mount, open, close, pick, ranked, quality, base, KEY, rawList};
})();
if(typeof module !== "undefined") module.exports = BCVoices;
