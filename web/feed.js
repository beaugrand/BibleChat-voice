/* BibleChat 📱 The Home feed: Home in two halves. The top half is the two big buttons (Tap and talk, Bible Lens);
   the bottom half is a deck of cards you swipe sideways, like a feed turned on its side.
   A new prayer's card ("spot": "row" in feed.json) sits in the row after today's prayer.

   The rules:
   - The two big buttons stay at the top, big and in the same place. The deck only ever sits under them. (They were
     made for a person who cannot see well, so nothing here moves them or takes the focus.)
   - The swipe row holds only verses, prayers and study paths (today's verse and prayer first, then a mix).
     It keeps loading more as the person swipes, six cards at a time.
   - Everything else is under the row, found by scrolling down (#homeMore): what is new in BibleChat, newest first,
     then the news, the Bible cover and Bible Lens, moved there as they are; their own code still draws them.
   - Everything in a card is real: the "what is new" cards are written by hand in feed.json (each one from the
     README status list); the verses come from the Bible that is open, the prayers from prayers.json, the study
     paths from paths/index.json. Nothing is made up and nothing is sent anywhere.
   - The mix changes each day (a day's order is fixed, so the feed does not jump around while you read).
   - It stops after 120 cards with "That is today's scroll", and a button back to the talk buttons. No streaks, no
     red badges, no pressure to come back.
   - Every card is a normal button or link, large enough to tap. There are ‹ › buttons too, for anyone who cannot swipe.
     Nothing moves by itself.

   index.html hands this file a small adapter (BCFeed.mount). tests/test_feed.py drives the pure parts in Node. */
"use strict";
const BCFeed = (() => {
  const BATCH = 6, MAX_CARDS = 120;
  const PATTERN = ["path", "verse", "prayer", "verse"];   // the swipe row holds only verses, prayers and study paths
  const NEWS_SHOWN = 3;   // "what is new" cards under the row before "Show more"
  let A = null, host = null, sentinel = null, obs = null, data = null, started = false, loading = null;
  let count = 0, finished = false;
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const T = x => (typeof tr === "function" ? tr(x) : x);

  /* ---------- the pure parts ---------- */
  function seedOf(str){ let h = 2166136261; for(const ch of String(str)){ h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(seed){   // a small, steady random generator: the same seed always gives the same numbers
    let a = seed >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  function shuffle(list, rnd){ const a = list.slice(); for(let i = a.length - 1; i > 0; i--){ const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  /* the short text of a prayer (a text or a list of lines), cut at a sentence or a word, never in the middle of one */
  function excerpt(text, max){
    const s = (Array.isArray(text) ? text.join(" ") : String(text || "")).replace(/\s+/g, " ").trim();
    max = max || 220;
    if(s.length <= max) return s;
    const cut = s.slice(0, max), dot = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
    if(dot > max * 0.5) return cut.slice(0, dot + 1);
    return cut.slice(0, cut.lastIndexOf(" ")).replace(/[,;:\s]+$/, "") + "…";
  }
  /* what to show next: a stream that goes round PATTERN. Each kind has its own list; "new" gives the hand-written
     cards first, newest first, then (once they are all shown) the "try this" cards in the day's order. A list that
     runs out is shuffled again, so the stream never repeats one card twice in a row and never runs dry. */
  function makeStream(pools, rnd){
    const left = {}, last = {};
    const take = kind => {
      const p = pools[kind]; if(!p || !p.items.length) return null;
      if(!left[kind] || !left[kind].length){ left[kind] = (p.firstInOrder && !p.used) ? p.items.slice() : shuffle(p.items, rnd); p.used = true;
        if(left[kind].length > 1 && last[kind] && left[kind][0].id === last[kind].id) left[kind].push(left[kind].shift()); }   // not the same card twice in a row
      last[kind] = left[kind].shift(); return last[kind];
    };
    let i = 0;
    return {next(){
      for(let tries = 0; tries < PATTERN.length; tries++){
        const kind = PATTERN[i++ % PATTERN.length], item = take(kind);
        if(item) return {kind, item};
      }
      return null;
    }};
  }

  /* ---------- the cards ---------- */
  const when = d => { try{ return new Date(d + "T12:00:00").toLocaleDateString(typeof UI_LANG !== "undefined" && UI_LANG !== "en" ? UI_LANG : undefined, {month: "short", day: "numeric"}); }catch(e){ return ""; } };
  function card(spec){
    const {kind, item} = spec;
    if(kind === "new"){
      const label = item.kind === "new" ? `✨ ${T(item.spot === "row" ? "New prayer" : "New")}${item.date ? " · " + when(item.date) : ""}` : `💡 ${T("Try this")}`;
      return `<small class="fd-lab">${esc(label)}</small><h3>${esc(item.icon || "")} ${esc(T(item.title))}</h3><p>${esc(T(item.text))}</p>
        <div class="fd-btns"><button type="button" class="btn" data-act="${esc(item.action.type)}" data-target="${esc(item.action.target || "")}">${esc(T(item.action.label))}</button></div>`;
    }
    if(kind === "verse"){
      return `<small class="fd-lab">📖 ${esc(T("A verse"))}</small><blockquote>${esc(item.text)}</blockquote><p class="fd-ref">${esc(item.label)}</p>
        <div class="fd-btns"><button type="button" class="btn" data-act="read" data-i="${esc(item.key)}">${esc(T("📖 Read the chapter"))}</button>
        <button type="button" class="btn" data-act="image" data-i="${esc(item.key)}">${esc(T("🖼 Image"))}</button>
        <button type="button" class="btn" data-act="ask" data-i="${esc(item.key)}">${esc(T("✨ Ask AI"))}</button></div>`;
    }
    if(kind === "prayer"){
      return `<small class="fd-lab">🙏 ${esc(T("A prayer"))}${item.category ? " · " + esc(T(item.category)) : ""}</small><h3>${esc(item.title)}</h3><p>${esc(excerpt(item.text))}</p>
        <div class="fd-btns"><button type="button" class="btn" data-act="prayer" data-target="${esc(item.id)}">${esc(T("🙏 Read the prayer"))}</button></div>`;
    }
    return "";   // study paths are drawn as the older "post" picture cards
  }
  function pathPost(p){
    const b = document.createElement("button"); b.type = "button"; b.className = "post fd-post";
    b.innerHTML = `<img src="paths/${esc(p.image)}" width="624" height="416" alt="" loading="lazy"><span><small>📜 ${esc(T("Study Path"))} · ${+p.steps} ${esc(T("steps"))}</small><b>${esc(p.title)}</b><i>${esc(p.share || p.opening_question || "")}</i></span>`;
    b.dataset.act = "path"; b.dataset.target = p.id;
    return b;
  }

  /* ---------- the deck on the page ---------- */
  let stream = null, verseKeys = {};
  const $ = id => document.getElementById(id);
  const slide = el => { el.classList.add("slide"); el.setAttribute("role", "group"); el.setAttribute("aria-roledescription", "card"); return el; };
  function wrap(...els){ const d = document.createElement("div"); for(const e of els) if(e) d.appendChild(e); return slide(d); }
  /* the verse of the day and today's prayer go into the row; every other old Home block goes under it (#homeMore).
     They keep their ids, so the code that draws them still finds them. */
  function adopt(){
    const q = id => $(id);
    for(const id of ["votd", "prayToday"]) if(q(id)){ const w = wrap(q(id)); w.dataset.adopted = "1"; host.appendChild(w); }
    if(!A.below) return;
    for(const id of ["newsCard", "homeCover"]){
      if(!q(id)) continue;
      if(id === "homeCover"){ const d = document.createElement("div"); d.className = "cover-slide";
        for(const e of [q("homeCover"), document.querySelector("#v-home .homeHint"), q("homeWhere")]) if(e) d.appendChild(e); A.below.appendChild(d); }
      else A.below.appendChild(q(id));
    }
    if(q("lensRow")) A.below.appendChild(q("lensRow"));
  }
  /* "what is new" and "try this", newest first, as a list under the row: a few at first, the rest on "Show more" */
  function announce(cards){
    if(!A.below || !cards.length) return;
    const list = document.createElement("div"); list.id = "newsList";
    cards.forEach((c, i) => { const el = document.createElement("article"); el.className = "fd"; el.innerHTML = card({kind: "new", item: c}); el.hidden = i >= NEWS_SHOWN; list.appendChild(el); });
    if(cards.length > NEWS_SHOWN){
      const b = document.createElement("button"); b.type = "button"; b.className = "btn"; b.id = "newsMore"; b.textContent = T("Show more");
      b.onclick = () => { for(const el of list.querySelectorAll("article[hidden]")) el.hidden = false; b.remove(); };
      list.appendChild(b);
    }
    list.addEventListener("click", act);
    A.below.insertBefore(list, A.below.firstChild);
  }
  function put(el){
    slide(el); host.insertBefore(el, sentinel);
    count++;
  }
  function more(){
    if(finished || !stream) return;
    let made = 0, guard = 0;
    while(made < BATCH && count < MAX_CARDS && guard++ < 40){
      const spec = stream.next(); if(!spec) break;
      let el;
      if(spec.kind === "path"){ el = pathPost(spec.item); }
      else{
        if(spec.kind === "verse"){ const t = A.verse(spec.item.ref); if(!t) continue; spec.item = Object.assign({}, spec.item, {text: t.text, label: t.label});
          verseKeys[spec.item.key] = spec.item; }
        el = document.createElement("article"); el.className = "fd"; el.innerHTML = card(spec);
        if(!el.innerHTML.trim()) continue;
      }
      put(el); made++;
    }
    if(count >= MAX_CARDS || !made){ end(); }
  }
  function end(){
    if(finished) return; finished = true; if(obs) obs.disconnect();
    const el = document.createElement("article"); el.className = "fd fd-end";
    el.innerHTML = `<h3>${esc(T("That is today's scroll."))}</h3><p>${esc(T("A new mix waits tomorrow."))}</p>
      <div class="fd-btns"><button type="button" class="btn primary" data-act="top">${esc(T("↑ Back to Tap and talk"))}</button></div>`;
    slide(el); host.insertBefore(el, sentinel);
  }
  /* the Bible was changed: give the verse cards already on the page that Bible's words */
  function refreshVerses(){
    for(const key in verseKeys){
      const v = verseKeys[key], t = A.verse(v.ref); if(!t) continue;
      const b = host.querySelector(`[data-act="read"][data-i="${key.replace(/"/g, '\\"')}"]`), el = b && b.closest("article"); if(!el) continue;
      v.text = t.text; v.label = t.label;
      el.querySelector("blockquote").textContent = t.text; el.querySelector(".fd-ref").textContent = t.label;
    }
  }
  function nudge(dir){
    const calm = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    host.scrollBy({left: dir * Math.max(200, host.clientWidth * 0.88), behavior: calm ? "auto" : "smooth"});
  }

  function act(e){
    const b = e.target.closest("[data-act]"); if(!b || !e.currentTarget.contains(b)) return;
    const a = b.dataset.act, t = b.dataset.target || "";
    if(a === "path") return A.openPath(t);
    if(a === "paths") return A.openPaths();
    if(a === "prayer") return A.openPrayer(t);
    if(a === "prayers") return A.openPrayers();
    if(a === "lens") return A.lens();
    if(a === "video") return A.video();
    if(a === "link") return A.link(t);
    if(a === "top") return A.top();
    const v = verseKeys[b.dataset.i]; if(!v) return;
    if(a === "read") return A.read(v.book, v.ch, v.v1);
    if(a === "image") return A.image(v.book, v.ch, v.v1, v.v2);
    if(a === "ask") return A.ask(`Help me understand ${v.label}: "${v.text}" What does it mean, and how can I live it out today?`);
  }

  /* a verse reference from a prayer ("Psalms 91:1-4"): kept to a single chapter and to three verses at most */
  function verseItems(prayers, parse){
    const seen = new Set(), out = [];
    for(const p of prayers) for(const r of (p.refs || [])){
      const x = parse(r); if(!x || x.v1 === null || x.c1 !== x.c2) continue;
      const v2 = Math.min(x.v2, x.v1 + 2), key = `${x.book}|${x.c1}|${x.v1}|${v2}`;
      if(seen.has(key)) continue; seen.add(key);
      out.push({id: key, key, ref: {book: x.book, ch: x.c1, v1: x.v1, v2}, book: x.book, ch: x.c1, v1: x.v1, v2});
    }
    return out;
  }

  /* 🌍 study paths and prayers on the cards follow the app language where a translation exists
     (paths/index.json "i18n" and prayers.<lang>.json); everything else stays in English */
  function load(){
    if(data) return Promise.resolve(data);
    const L = typeof UI_LANG !== "undefined" ? UI_LANG : "en", get = (u, none) => fetch(u).then(r => r.ok ? r.json() : none).catch(() => none);
    return loading || (loading = Promise.all([get("feed.json", {cards: []}), get("prayers.json", {prayers: []}), get("paths/index.json", []),
      L === "de" || L === "es" ? get("prayers." + L + ".json", {prayers: {}}) : {prayers: {}}
    ]).then(([f, p, i, tr_]) => {
      const names = Object.fromEntries((p.categories || []).map(c => [c.id, c.name]));
      data = {cards: f.cards || [],
        prayers: (p.prayers || []).map(x => { const t = (tr_.prayers || {})[x.id] || {};
          return Object.assign({}, x, {title: t.title || x.title, text: t.text || x.text, category: names[x.category] || x.category}); }),
        paths: (i || []).filter(x => !x.group && x.image).map(x => { const t = (x.i18n || {})[L] || {};
          return Object.assign({}, x, {title: t.title || x.title, share: t.share || (t.title ? t.opening_question : x.share), opening_question: t.opening_question || x.opening_question}); })};
      return data; }));
  }

  /* the app language was changed: build the cards again in the new one */
  function relang(){
    if(!started) return;
    if(obs) obs.disconnect();
    for(const el of host.querySelectorAll(".slide:not([data-adopted])")) el.remove();
    const list = $("newsList"); if(list) list.remove();
    stream = null; verseKeys = {}; count = 0; finished = false; started = false; data = null; loading = null;
    ready();
  }

  function mount(adapter){
    A = adapter; host = A.host; if(!host) return;
    host.setAttribute("role", "region"); host.setAttribute("aria-label", T("Cards: swipe sideways, or use the arrow buttons"));
    host.tabIndex = 0;
    host.addEventListener("click", act);
    host.addEventListener("keydown", e => { if(e.key === "ArrowRight") { nudge(1); e.preventDefault(); } else if(e.key === "ArrowLeft") { nudge(-1); e.preventDefault(); } });
    const prev = $("deckPrev"), next = $("deckNext");
    if(prev) prev.onclick = () => nudge(-1);
    if(next) next.onclick = () => nudge(1);
    sentinel = document.createElement("div"); sentinel.className = "fd-sentinel"; sentinel.setAttribute("aria-hidden", "true");
    adopt(); host.appendChild(sentinel);   // the old Home blocks go into the deck straight away, so nothing flashes in the wrong place
  }
  /* called when the Bible is ready (and again each time Home is built): starts the feed once */
  function ready(){
    if(started || !host || !A) return; started = true;
    load().then(d => {
      const day = new Date().toLocaleDateString("en-CA"), rnd = rng(seedOf("bc-feed-" + day));
      const cards = d.cards.slice().sort((a, b) => (a.kind === "new" ? 0 : 1) - (b.kind === "new" ? 0 : 1) || String(b.date || "").localeCompare(String(a.date || "")));
      const pools = {
        path: {items: d.paths},
        prayer: {items: d.prayers},
        verse: {items: verseItems(d.prayers, r => BCPaths.parseRef(r))}
      };
      stream = makeStream(pools, rnd);
      announce(cards.filter(c => c.spot !== "row"));
      /* a new prayer is announced in the swipe row itself, right after today's prayer */
      for(const c of cards.filter(c => c.spot === "row")){ const el = document.createElement("article"); el.className = "fd"; el.innerHTML = card({kind: "new", item: c}); put(el); }
      more();
      if("IntersectionObserver" in window){
        obs = new IntersectionObserver(es => { if(es.some(x => x.isIntersecting)) more(); }, {root: host, rootMargin: "0px 600px 0px 600px"});
        obs.observe(sentinel);
      }else{ while(!finished && count < MAX_CARDS) more(); }
    }).catch(() => { started = false; });
  }
  return {mount, ready, relang, refreshVerses, nudge, excerpt, makeStream, seedOf, rng, shuffle, verseItems, PATTERN, MAX_CARDS, BATCH};
})();
if(typeof module !== "undefined") module.exports = BCFeed;
