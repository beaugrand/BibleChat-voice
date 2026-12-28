/* BibleChat 🔈 Bluetooth route: makes the phone send spoken text to the Bluetooth speaker or car stereo.

   Why: on an iPhone, the browser's built-in voice (speechSynthesis) can stay on the phone's own speaker even when
   a Bluetooth speaker plays music fine. The phone only sends sound to Bluetooth when a page is playing real media.
   So, whenever BibleChat speaks, this file also plays one second of silence on a loop. The phone then treats the
   page like a music player and keeps the sound on the Bluetooth speaker. When nothing has been spoken for 3 seconds,
   or when the microphone opens (voice.js calls BCRoute.release()), the silence stops, so nothing keeps playing.

   It wraps speechSynthesis.speak, so every reader (Listen, Prayers, Study Paths, Tap and talk, guided study, Bible Lens,
   voice Preview) gets it without changes. When the 🗣 downloaded voice (web/supertonic.js) is on and ready, the same
   wrapper plays the speech as real sound instead of using the phone's built-in voice. Nothing is recorded, downloaded or sent anywhere: the silence is made here.
   tests/test_route.py drives this file in Node with a pretend phone. */
"use strict";
const BCRoute = (() => {
  const W = typeof window !== "undefined" ? window : globalThis;
  const IDLE_MS = 3000;   // stop the silence after this long without speech
  let el = null, timer = null, wrapped = false;

  /* one second of silence as a tiny WAV file (8000 samples of 8-bit silence), built here: no download */
  function silenceUri(){
    const n = 8000, b = new Uint8Array(44 + n), d = new DataView(b.buffer);
    const s = (o, t) => { for(let i = 0; i < t.length; i++) b[o + i] = t.charCodeAt(i); };
    s(0, "RIFF"); d.setUint32(4, 36 + n, true); s(8, "WAVE"); s(12, "fmt "); d.setUint32(16, 16, true);
    d.setUint16(20, 1, true); d.setUint16(22, 1, true); d.setUint32(24, 8000, true); d.setUint32(28, 8000, true);
    d.setUint16(32, 1, true); d.setUint16(34, 8, true); s(36, "data"); d.setUint32(40, n, true);
    b.fill(128, 44);   // 128 is silence in 8-bit sound
    let bin = ""; for(let i = 0; i < b.length; i++) bin += String.fromCharCode(b[i]);
    return "data:audio/wav;base64," + W.btoa(bin);
  }
  const busy = () => {
    try{ if(typeof BCNeural !== "undefined" && BCNeural.busy()) return true; }catch(e){}   // the downloaded voice is making or playing sound
    try{ const s = W.speechSynthesis; return !!(s && (s.speaking || s.pending)); }catch(e){ return false; }
  };
  const playing = () => !!el;

  function playback(){ try{ if(W.navigator && W.navigator.audioSession) W.navigator.audioSession.type = "playback"; }catch(e){} }
  function hold(){
    playback();
    if(!el && typeof W.Audio === "function"){
      try{
        el = new W.Audio(silenceUri()); el.loop = true; el.volume = 1; el.setAttribute && el.setAttribute("playsinline", "");
        const p = el.play(); if(p && p.catch) p.catch(() => { el = null; });   // refused (no tap yet): try again at the next speech
      }catch(e){ el = null; }
    }
    clearInterval(timer); let quiet = 0;
    timer = setInterval(() => { quiet = busy() ? 0 : quiet + 1000; if(quiet >= IDLE_MS) release(); }, 1000);
  }
  function release(){
    clearInterval(timer); timer = null;
    if(el){ const x = el; el = null; try{ x.pause(); }catch(e){} try{ x.removeAttribute && x.removeAttribute("src"); x.load && x.load(); }catch(e){} }
  }
  function wrap(){
    if(wrapped) return; const s = W.speechSynthesis; if(!s || typeof s.speak !== "function") return;
    const orig = s.speak.bind(s), origCancel = typeof s.cancel === "function" ? s.cancel.bind(s) : null;
    try{
      s.speak = u => {
        // 🗣 the downloaded voice (web/supertonic.js), when turned on: get its player started while the tap still counts
        try{ if(typeof BCNeural !== "undefined") BCNeural.unlock(); }catch(e){}
        // when it is ready it is played as real sound, like music, so the silent loop is not needed
        try{ if(typeof BCNeural !== "undefined" && BCNeural.active(u)){ release(); playback(); BCNeural.speak(u); return; } }catch(e){}
        try{ hold(); }catch(e){}
        return orig(u);
      };
      if(origCancel) s.cancel = () => { try{ if(typeof BCNeural !== "undefined") BCNeural.cancel(); }catch(e){} return origCancel(); };
      wrapped = true;
    }catch(e){}
  }
  wrap();
  return {hold, release, playing, wrap, silenceUri};
})();
if(typeof module !== "undefined") module.exports = BCRoute;
