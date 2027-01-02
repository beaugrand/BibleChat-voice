/* BibleChat visit counter: GoatCounter (free, open source, no cookies). Hans reads the numbers at
   https://biblechat.goatcounter.com. Counts that BibleChat was opened and which tabs are used, once per visit each.
   Never a verse, a search or a note: every count has a fixed name, never the page address.
   Love → About → "Count my visits" turns it off (GoatCounter's own switch: localStorage "skipgc").
   Only the published website counts, never a computer running its own copy. */
"use strict";
const BCVisits = (() => {
  const on = location.hostname === "beaugrand.github.io";
  const seen = {}, wait = [];
  let ready = false;
  function off(){ try{ return localStorage.getItem("skipgc") === "t"; }catch(e){ return false; } }
  function setOff(v){ try{ if(v) localStorage.setItem("skipgc", "t"); else localStorage.removeItem("skipgc"); }catch(e){} }
  function send(v){ try{ if(ready) window.goatcounter.count(v); else wait.push(v); }catch(e){} }
  function part(name){ if(!on || off() || seen[name]) return; seen[name] = 1; send({path: name, title: name, event: true}); }
  function start(path, title){
    if(!on || off()) return;
    const sc = document.createElement("script"); sc.async = true; sc.src = "https://gc.zgo.at/count.js";
    sc.dataset.goatcounter = "https://biblechat.goatcounter.com/count";
    sc.dataset.goatcounterSettings = JSON.stringify({no_onload: true});
    sc.onload = () => { ready = true; send({path, title}); wait.splice(0).forEach(send); };
    document.head.appendChild(sc);
  }
  return {start, part, off, setOff};
})();
