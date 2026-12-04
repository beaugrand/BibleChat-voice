"""🗣 Choose a voice on the phone (web/voices.js): which voice reads aloud, the saved choice, and the sheet.

The choosing rules run in Node with a pretend list of iPhone voices."""
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


HARNESS = r"""
const V = require(process.argv[1] + "/voices.js");
const v = (name, lang, uri, extra) => Object.assign({name, lang, voiceURI: uri, localService: true, default: false}, extra || {});
const list = [
  v("Bells", "en-US", "com.apple.speech.synthesis.voice.Bells"),
  v("Samantha", "en-US", "com.apple.voice.compact.en-US.Samantha", {default: true}),
  v("Ava", "en-US", "com.apple.voice.enhanced.en-US.Ava"),
  v("Lee", "en-AU", "com.apple.voice.premium.en-AU.Lee"),
  v("Zoe (Premium)", "en-US", "com.apple.voice.premium.en-US.Zoe"),
  v("Anna", "de-DE", "com.apple.voice.compact.de-DE.Anna"),
  v("Helena", "de_DE", "com.apple.voice.enhanced.de-DE.Helena"),
  v("Nora", "nb-NO", "com.apple.voice.compact.nb-NO.Nora"),
  v("Tingting", "zh-CN", "com.apple.voice.compact.zh-CN.Tingting"),
  v("Meijia", "zh-TW", "com.apple.voice.compact.zh-TW.Meijia"),
];
const name = x => x ? x.name : null;
const out = {
  autoEn: name(V.pick(list, "en-US", {})),                // Premium in the right region wins
  autoEnGB: name(V.pick(list, "en-GB", {})),              // no en-GB voice: still the best English one
  autoDe: name(V.pick(list, "de-DE", {})),                // Enhanced before compact, de_DE counts as German
  chosenLee: name(V.pick(list, "en-US", {en: "com.apple.voice.premium.en-AU.Lee"})),
  chosenGone: name(V.pick(list, "en-US", {en: "com.apple.voice.premium.en-US.Gone"})),
  chosenWrongLang: name(V.pick(list, "de-DE", {de: "com.apple.voice.premium.en-AU.Lee"})),
  englishChoiceNotForGerman: name(V.pick(list, "de-DE", {en: "com.apple.voice.premium.en-AU.Lee"})),
  norwegian: name(V.pick(list, "nb-NO", {})),
  taiwan: name(V.pick(list, "zh-TW", {})),
  noVoice: V.pick(list, "fi-FI", {}),
  bellsLast: V.ranked(list, "en-US").map(name).pop(),
  quality: list.map(V.quality),
  raw: V.rawList(list.slice(0, 2)),
};
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
class VoiceChoiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run(["node", "-e", HARNESS, WEB], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise AssertionError(r.stderr)
        cls.out = json.loads(r.stdout)

    def test_automatic_prefers_premium_then_enhanced(self):
        self.assertEqual(self.out["autoEn"], "Zoe (Premium)")
        self.assertIn(self.out["autoEnGB"], ("Lee", "Zoe (Premium)"))   # no en-GB voice: a Premium English one
        self.assertEqual(self.out["autoDe"], "Helena")
        self.assertEqual(self.out["quality"], [-1, 0, 2, 3, 3, 0, 2, 0, 0, 0])

    def test_the_chosen_voice_is_used_for_its_language_only(self):
        self.assertEqual(self.out["chosenLee"], "Lee")                    # an Australian voice may read an American Bible
        self.assertEqual(self.out["chosenGone"], "Zoe (Premium)")         # a deleted voice: back to the best one
        self.assertEqual(self.out["chosenWrongLang"], "Helena")           # never read German with an English voice
        self.assertEqual(self.out["englishChoiceNotForGerman"], "Helena")

    def test_languages_filed_under_several_codes(self):
        self.assertEqual(self.out["norwegian"], "Nora")
        self.assertEqual(self.out["taiwan"], "Meijia")
        self.assertIsNone(self.out["noVoice"])
        self.assertEqual(self.out["bellsLast"], "Bells")

    def test_full_list_shows_name_language_and_uri(self):
        self.assertEqual(self.out["raw"], "1. Bells | en-US | com.apple.speech.synthesis.voice.Bells\n"
                                          "2. Samantha | en-US | com.apple.voice.compact.en-US.Samantha | default")


class VoiceSheetTest(unittest.TestCase):
    def test_every_reader_goes_through_the_choice(self):
        s = read("web", "index.html")
        self.assertIn('<script src="voices.js"></script>', s)
        self.assertIn("function pickVoice(lang){ return BCVoices.pick(voices, lang, store.get(BCVoices.KEY, {})); }", s)
        # Listen, Lens (sayStart), Tap and talk, Study Paths and guided study, Prayers all ask pickVoice
        self.assertIn("voice: lang => { loadVoices(); return pickVoice(lang); }", s)
        self.assertIn("voice: kind => { loadVoices(); const lang = kind === \"reader\" ? bibleLang() : \"en-US\"; return {lang, voice: pickVoice(lang)}; }", s)
        self.assertEqual(s.count("new SpeechSynthesisUtterance"), 1)   # the chapter reader; the others live in the .js files
        for f in ("prayers.js", "paths.js", "voice.js"):
            self.assertIn("A.voice", read("web", f), f)

    def test_sheet_has_list_preview_settings_hint_and_raw_list(self):
        s = read("web", "index.html")
        sheet = s[s.index('<div class="sheet" id="vcSheet"'):s.index("</div></div>", s.index('id="vcSheet"'))]
        for part in ("🗣 Choose a voice", 'id="vcList"', 'id="vcLang"', 'id="vcWhere"', 'id="vcRawList"', 'id="vcCopy"',
                     "Premium or Enhanced", "saved on this phone"):
            self.assertIn(part, sheet, part)
        self.assertIn("Settings → Accessibility → Spoken Content → Voices", s)
        self.assertIn('id="voiceChoose"', s)   # in Read, next to Listen
        self.assertIn('id="voiceMore"', s)     # in "A voice for this language"
        js = read("web", "voices.js")
        self.assertIn("Preview", js)
        self.assertIn("console.log(", js)      # the full list also goes to the console

    def test_kept_offline_published_and_translated(self):
        self.assertIn('"voices.js"', read("web", "sw.js"))
        self.assertIn('"voices.js"', read("web", "build_study.py"))
        src = read("web", "i18n.js")
        for phrase in ("Choose a voice", "🗣 Voice", "Preview", "Automatic: the best voice", "Voice saved on this phone",
                       "All voices this browser gives BibleChat:"):
            m = re.search(r'^' + re.escape(json.dumps(phrase, ensure_ascii=False)) + r': \[(.*)\],$', src, re.M)
            self.assertTrue(m, phrase)
            self.assertEqual(len(json.loads("[" + m.group(1) + "]")), 7, phrase)


if __name__ == "__main__":
    unittest.main()
