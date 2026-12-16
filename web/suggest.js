/* BibleChat 🔎 typing suggestions: type "j" and the words that start with j (Jesus, Jacob, Joseph…) show under the field;
   tap one to use it. Used by Search, Study Paths and Prayers. Everything is worked out on the phone, from the text already
   loaded; nothing is sent anywhere and nothing is remembered here.

   BCSuggest.vocab(texts)               → a sorted list of [word, how often] from some texts (built once, by the page)
   BCSuggest.words(vocab, text, max)    → items that finish the LAST word of what was typed
   BCSuggest.attach(input, items, pick) → shows items(text) under the field; pick(value) runs when one is tapped.
                                          An item is {label, value, icon?}; value is the whole new text of the field. */
(function(root){
  "use strict";
  const SKIP = new Set("the and for you your are was were with that this from not but his her him she they them have has had will shall unto thou thee thy yet who whom what when then than also into upon all any can out our their there these those which would could should been being its let may more most one two".split(" "));
  function vocab(texts){
    const m = new Map();   // word → [how often, how often with a capital letter]
    for(const t of texts) for(const w of (String(t).match(/\p{L}[\p{L}'’-]*/gu) || [])){
      const l = w.toLowerCase(); if(l.length < 3 || SKIP.has(l)) continue;
      const e = m.get(l) || m.set(l, [0, 0]).get(l); e[0]++; if(w[0] !== l[0]) e[1]++; }
    return [...m].map(([w, e]) => [w, e[0], e[1]]).sort((a, b) => a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0);
  }
  /* the words that start with the last word typed, the most used first */
  function words(v, text, max){
    const m = String(text).match(/^([\s\S]*?)([\p{L}][\p{L}'’-]*)$/u); if(!m || !v || !v.length) return [];
    const head = m[1], tail = m[2].toLowerCase();
    let lo = 0, hi = v.length;   // first word that is not before the typed start
    while(lo < hi){ const mid = (lo + hi) >> 1; if(v[mid][0] < tail) lo = mid + 1; else hi = mid; }
    const hits = [];
    for(let i = lo; i < v.length && v[i][0].startsWith(tail); i++) if(v[i][0] !== tail) hits.push(v[i]);
    hits.sort((a, b) => b[1] - a[1]);
    const up = w => w[0].toUpperCase() + w.slice(1);
    return hits.slice(0, max || 6).map(([w, n, caps]) => { const l = caps * 2 > n || /^\p{Lu}/u.test(m[2]) ? up(w) : w; return {label: l, value: head + l, icon: "🔎"}; });
  }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  function attach(input, items, pick){
    if(!input || input._sg) return; input._sg = true;
    const host = input.parentNode;
    if(getComputedStyle(host).position === "static") host.style.position = "relative";
    const box = document.createElement("div"); box.className = "sg-box"; box.setAttribute("role", "listbox"); box.hidden = true; host.appendChild(box);
    let cur = [], on = -1;
    const hide = () => { box.hidden = true; on = -1; };
    const draw = () => {
      const text = input.value, typed = (text.match(/[\p{L}][\p{L}'’-]*$/u) || [""])[0];
      cur = text.trim() ? (items(text) || []).slice(0, 8) : [];
      if(!cur.length){ hide(); return; }
      box.innerHTML = cur.map((it, i) => `<button type="button" role="option" class="sg-it${i === on ? " sg-on" : ""}" data-i="${i}"><span class="sg-ic" aria-hidden="true">${esc(it.icon || "🔎")}</span><span class="sg-tx">${
        it.label.toLowerCase().startsWith(typed.toLowerCase()) && typed ? "<b>" + esc(it.label.slice(0, typed.length)) + "</b>" + esc(it.label.slice(typed.length)) : esc(it.label)}</span></button>`).join("");
      box.hidden = false;
    };
    const choose = i => { const it = cur[i]; if(!it) return; hide(); input.value = it.value; pick(it.value); };
    input.addEventListener("input", () => { on = -1; draw(); });
    input.addEventListener("focus", draw);
    input.addEventListener("blur", () => setTimeout(hide, 180));
    input.addEventListener("keydown", e => {
      if(box.hidden) return;
      if(e.key === "ArrowDown" || e.key === "ArrowUp"){ e.preventDefault(); on = (on + (e.key === "ArrowDown" ? 1 : -1) + cur.length) % cur.length; draw(); }
      else if(e.key === "Enter" && on >= 0){ e.preventDefault(); choose(on); }
      else if(e.key === "Escape") hide();
    });
    box.addEventListener("mousedown", e => e.preventDefault());   // the field keeps its focus while a suggestion is tapped
    box.addEventListener("click", e => { const b = e.target.closest(".sg-it"); if(b) choose(+b.dataset.i); });
    const f = input.form; if(f) f.addEventListener("submit", hide);
    return {show: draw, hide};
  }
  const css = document.createElement("style");
  css.textContent = `.sg-box{position:absolute;left:0;right:0;top:100%;z-index:40;margin-top:2px;background:var(--card);border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.18);overflow:hidden}
.sg-box[hidden]{display:none}
.sg-it{display:flex;align-items:center;gap:10px;width:100%;text-align:left;border:0;border-bottom:1px solid var(--line);background:none;color:inherit;font:inherit;font-size:16px;padding:11px 14px;cursor:pointer}
.sg-it:last-child{border-bottom:0}.sg-it:hover,.sg-on{background:var(--line)}
.sg-ic{flex:none;width:22px;text-align:center;opacity:.75}.sg-tx b{font-weight:800}`;
  (document.head || document.documentElement).appendChild(css);
  const api = {vocab, words, attach};
  if(typeof module !== "undefined" && module.exports) module.exports = api; else root.BCSuggest = api;
})(typeof window !== "undefined" ? window : globalThis);
