# PyInstaller recipe for BibleChat (Windows, Mac and Linux).  Build with:  pyinstaller --noconfirm BibleChat.spec
import os, sys
from PyInstaller.utils.hooks import collect_all

import importlib.util

# ✨ the whole phone app (served at /app/ by bibleask/phoneapp.py): every file of web/ except the build scripts
phone = [("web/" + n, "web") for n in sorted(os.listdir("web")) if os.path.isfile("web/" + n) and not n.endswith(".py")]
datas = phone + [("bibleask/web", "bibleask/web"), ("bibleask/data", "bibleask/data"), ("LICENSE", "."), ("NOTICE", "."), ("THIRD_PARTY_NOTICES.md", "."),
         ("web/paths.js", "web"), ("web/quoted.json", "web"), ("web/paths", "web/paths"),   # 📜 Study Paths, shared with the phone
         ("web/prayers.js", "web"), ("web/prayers.json", "web"), ("web/prayers.es.json", "web"), ("web/prayers.de.json", "web"), ("web/guide.js", "web"), ("web/guide.json", "web")]   # 🙏 Prayers; 📌 the search guide
if os.environ.get("BIBLECHAT_COMPAT"):  # engine compiled without AVX2, for older processors
    open("bibleask/compat_build.flag", "w").write("1")
    datas.append(("bibleask/compat_build.flag", "bibleask"))
for extra in ("bundled_models", "hf_cache"):  # AI models pre-fetched by packaging/fetch_models.py,
    if os.path.isdir(extra):                  # baked in so the finished app needs no first-run download
        datas.append((extra, extra))

binaries, hiddenimports = [], ["numpy"]   # numpy runs the meaning search (bibleask/meaning.py)
for pkg in ("llama_cpp", "pypdfium2", "pypdfium2_raw", "certifi", "torch", "transformers", "pocket_tts"):
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hiddenimports += h
    except Exception:
        pass

a = Analysis(["chat_app.py"], datas=datas, binaries=binaries, hiddenimports=hiddenimports,
             excludes=["tkinter", "matplotlib", "PIL.ImageTk"])
pyz = PYZ(a.pure)
ICON = "packaging/biblechat.ico" if sys.platform.startswith("win") and os.path.isfile("packaging/biblechat.ico") else None
# Windows: a small "BibleChat is starting… please wait" picture the moment the app is double-clicked (the first
# start can take 15 seconds or more); bibleask/server.py closes it when the browser opens. PyInstaller's splash
# screen doesn't work on the Mac, and if it can't be made here the app is simply built without it.
splash = None
if sys.platform.startswith("win") and os.path.isfile("packaging/splash.png"):
    try:
        splash = Splash("packaging/splash.png", binaries=a.binaries, datas=a.datas, text_pos=None,
                        minify_script=True, always_on_top=False)
    except Exception as err:
        print("No splash screen:", err)
        splash = None
exe = EXE(pyz, a.scripts, *([splash] if splash else []), [], exclude_binaries=True, name="BibleChat", icon=ICON,
          console=sys.platform.startswith("linux"))   # no black window on Windows/Mac; Linux prints the address

# A second, hidden helper: Pocket TTS's own server, bundled right alongside so BibleChat can speak
# its answers with no separate install step. bibleask/server.py launches it automatically.
exes, all_binaries, all_zipfiles, all_datas = [exe], a.binaries, a.zipfiles, a.datas
if splash:
    all_binaries = all_binaries + splash.binaries
if os.path.isfile("pocket_tts_entry.py") and importlib.util.find_spec("pocket_tts"):  # only when the voice is installed
    a2 = Analysis(["pocket_tts_entry.py"], hiddenimports=hiddenimports, excludes=["tkinter", "matplotlib"])
    pyz2 = PYZ(a2.pure)
    exe2 = EXE(pyz2, a2.scripts, [], exclude_binaries=True, name="PocketTTS", console=False)
    exes.append(exe2)
    all_binaries += a2.binaries; all_zipfiles += a2.zipfiles; all_datas += a2.datas

coll = COLLECT(*exes, all_binaries, all_zipfiles, all_datas, name="BibleChat")
if sys.platform == "darwin":
    app = BUNDLE(coll, name="BibleChat.app", bundle_identifier="local.biblechat")
