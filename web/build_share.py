"""Short share pages for the phone site: one small page per Study Path, series and prayer, plus one for each list.

    p/<path-id>/index.html       opens  #/path/<id>/1          (a Study Path, at step 1)
    p/index.html                 opens  #/paths                (all the Study Paths)
    series/<series-id>/index.html opens #/paths/series/<id>    (a folder of study sessions)
    group/<group-name>/index.html opens #/paths/group/<name>   (a Bible study group's folder, the next study first)
    pray/<prayer-id>/index.html  opens  #/prayers/<id>         (one prayer)
    pray/index.html              opens  #/prayers              (all the prayers)
    read/<book>/<chapter>/index.html  opens  the chapter       (Bible chapter or verse: ?b=<bible id>&v=<verse>)

Why: a link with "#/path/…" in it shows the same general picture everywhere it is posted, and some apps add their own
tracking to the end of a link (Facebook Messenger adds "?fbclid=…" after the "#"). A short page has the path's or prayer's
own title, question and picture for the preview (Open Graph tags; Facebook, Messenger, WhatsApp, iMessage and others read
them), and then opens BibleChat at that path or prayer. Anything an app adds to the short address is simply ignored.

paths.js (linkOf) makes these addresses when someone presses Share. web/build_study.py calls write_share_pages().

Usage:  python web/build_share.py OUT_DIR
"""
from __future__ import annotations

import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
SITE = "https://beaugrand.github.io/BibleChat-voice/"
OG_PATHS = "paths/img/og-studypaths.jpg"
OG_PRAYERS = "paths/img/og-prayers.jpg"
OG_READ = "paths/img/og-read.jpg"

# chapters in each of the 66 books, in the order of bibleask.loaders.PROTESTANT_BOOKS (1,189 chapters in all)
CHAPTERS = [50, 40, 27, 36, 34, 24, 21, 4, 31, 24, 22, 25, 29, 36, 10, 13, 10, 42, 150, 31, 12, 8, 66, 52, 5, 48, 12, 14, 3, 9, 1, 4, 7, 3, 3, 3, 2, 14, 4,
            28, 16, 24, 21, 28, 16, 16, 13, 6, 6, 4, 4, 5, 3, 6, 4, 3, 1, 13, 5, 5, 3, 5, 1, 1, 1, 22]

PAGE = """<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · BibleChat</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="BibleChat">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{image}">
<meta property="og:image:secure_url" content="{image}">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="{width}">
<meta property="og:image:height" content="{height}">
<meta property="og:image:alt" content="{title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{image}">
<meta name="theme-color" content="#16191d">
<style>
body{{margin:0;background:#16191d;color:#e9ecef;font:17px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;display:flex;min-height:100vh;align-items:center;justify-content:center}}
main{{max-width:520px;margin:20px;background:#1f2328;border:1px solid #343a40;border-radius:16px;overflow:hidden}}
img{{display:block;width:100%;height:auto;max-height:300px;object-fit:cover}}
div{{padding:16px 18px 20px}}h1{{font:700 24px/1.25 Georgia,serif;color:#d9b44a;margin:0 0 8px}}p{{margin:0 0 14px}}
a{{display:inline-block;background:#d9b44a;color:#16191d;font-weight:700;text-decoration:none;border-radius:10px;padding:11px 18px}}
small{{display:block;color:#9aa3ad;margin-top:12px}}
</style>
</head>
<body>
<main>
<img src="{image}" alt="">
<div>
<h1>{title}</h1>
<p>{desc}</p>
<a href="{app}">{button}</a>
<small>{small}</small>
</div>
</main>
<script>location.replace({app_js} );</script>
</body>
</html>
"""


def share_image(p: dict, web: str = WEB) -> str:
    """The picture of a shared link: paths/img/og-<id>.jpg (1200×630, the size Facebook, WhatsApp and Messages use for a
    large preview) when the path has one, else its card picture (624×416, shown smaller)."""
    og = f"paths/img/og-{p['id']}.jpg"
    return og if os.path.exists(os.path.join(web, *og.split("/"))) else "paths/" + p["image"]


def short(text: str, n: int = 220) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def jpeg_size(path: str) -> tuple[int, int]:
    """Width and height of a JPEG, read from its header (no image library on the build machine)."""
    with open(path, "rb") as f:
        data = f.read()
    i = 2
    while i < len(data) - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker, size = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):   # start of frame
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + size
    raise ValueError(f"not a JPEG: {path}")


def page(out: str, rel: str, title: str, desc: str, image: str, app: str, kind: str, button: str, lang: str = "en",
         small: str | None = None, app_js: str | None = None) -> str:
    """Write OUT/<rel>index.html. `app` is the address of BibleChat at the path or prayer, relative to the page."""
    e = lambda s: html.escape(str(s), quote=True)  # noqa: E731
    url = SITE + rel
    # Facebook and Messenger show a broken or empty picture on the first share of a link unless the page says how big the
    # picture is; "?v=" makes them fetch it afresh instead of using a copy they kept from before the size was given
    width, height = jpeg_size(os.path.join(WEB, *image.split("/")))
    body = PAGE.format(title=e(title), desc=e(short(desc)), url=e(url), image=e(SITE + image + "?v=2"), width=width, height=height, app=e(app),
                       app_js=app_js or json.dumps(app), kind=e(kind), button=e(button), lang=e(lang),
                       small=e(small or f"{kind} in BibleChat. Free, no sign-up, nothing to install."))
    path = os.path.join(out, *rel.strip("/").split("/"), "index.html") if rel else os.path.join(out, "index.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)
    return path


def write_share_pages(out: str, web: str = WEB) -> list[str]:
    with open(os.path.join(web, "paths", "index.json"), encoding="utf-8") as f:
        paths = json.load(f)
    with open(os.path.join(web, "prayers.json"), encoding="utf-8") as f:
        prayers = json.load(f)
    written: list[str] = []
    images = {p["id"]: share_image(p, web) for p in paths if p.get("image")}
    written.append(page(out, "p/", "BibleChat Study Paths: free guided Bible studies",
                        "The verses side by side, the Hebrew and Greek words, and questions. Free, no sign-up, on any phone or computer.",
                        OG_PATHS, "../#/paths", "Study Paths", "📜 Open the Study Paths"))
    series = {}
    for p in paths:
        written.append(page(out, f"p/{p['id']}/", p["title"], p.get("share") or p.get("opening_question", ""), images.get(p["id"], OG_PATHS),
                            f"../../#/path/{p['id']}/1", "A guided Bible study", "📜 Start this study"))
        se = p.get("series")
        if isinstance(se, dict) and se.get("id") and (se["id"] not in series or se.get("session", 99) < series[se["id"]][0].get("session", 99)):
            series[se["id"]] = (se, p)
    for sid, (se, first) in series.items():
        written.append(page(out, f"series/{sid}/", se.get("title", sid), se.get("share") or f"{se.get('of', '')} study sessions, Daniel and Revelation side by side.".strip(),
                            images.get(first["id"], OG_PATHS), f"../../#/paths/series/{sid}", "Study sessions", "📂 Open the sessions"))
    groups = {}
    for p in paths:   # a Bible study group: its folder, with the picture of its newest study
        if p.get("group"):
            gid = re.sub(r"[^a-z0-9]+", "-", p["group"].lower().replace("’", "'")).strip("-")[:60]
            if gid not in groups or p.get("study_date", "") > groups[gid][1].get("study_date", ""):
                groups[gid] = (p["group"], p)
    for gid, (name, newest) in groups.items():
        written.append(page(out, f"group/{gid}/", name, "The chapters this Bible study group studies, the next one first: read ahead and come prepared.",
                            images.get(newest["id"], OG_PATHS), f"../../#/paths/group/{gid}", "Bible study group", "👥 Open the group"))
    written.append(page(out, "pray/", "BibleChat Prayers", "Prayers drawn from the Bible, and the prayers the Bible itself records. Pray, listen, share.",
                        OG_PRAYERS, "../#/prayers", "Prayers", "🙏 Open the prayers"))
    for p in prayers["prayers"]:
        rs = [r.replace("-", "–") for r in p.get("refs", [])]
        refs = "; ".join(rs[:2]) + (" and more" if len(rs) > 2 else "")
        desc = (f"{short(p['text'][0], 170)} ({refs})" if p.get("text") else f"A prayer the Bible itself records: {refs}.")
        img = next((images[x] for x in p.get("paths", []) if x in images), OG_PRAYERS)
        written.append(page(out, f"pray/{p['id']}/", p["title"] if "prayer" in p["title"].lower() else f"{p['title']}: a prayer", desc, img,
                            f"../../#/prayers/{p['id']}", "A prayer", "🙏 Pray it in BibleChat"))
    written += language_pages(out, web, paths, prayers, images)
    written += chapter_pages(out)
    return written


def book_slug(book: str) -> str:
    """'1 John' -> '1-john', 'Song of Solomon' -> 'song-of-solomon' (the same rule as shareBookSlug in web/index.html)."""
    return re.sub(r"[^a-z0-9]+", "-", book.lower()).strip("-")


def chapter_pages(out: str) -> list[str]:
    """📖 One short page for every chapter of the 66 books: read/<book>/<chapter>/. A verse or chapter link made with
    "#/<bible>/<book>/<chapter>" shows the general BibleChat picture in Messages, WhatsApp and Facebook, because those apps
    never read what comes after the "#". This page carries the chapter's own title ("Matthew 1") and a Bible picture, then
    opens BibleChat at the Bible and verse named in the link's ?b= and ?v= (the page itself is the same for every Bible)."""
    sys.path.insert(0, ROOT)
    from bibleask.loaders import PROTESTANT_BOOKS
    assert len(PROTESTANT_BOOKS) == len(CHAPTERS)
    written = []
    for book, n in zip(PROTESTANT_BOOKS, CHAPTERS):
        for ch in range(1, n + 1):
            js = ("(function(){var q=new URLSearchParams(location.search),b=q.get('b'),v=q.get('v'),h='';"
                  f"if(b)h='#/'+encodeURIComponent(b)+'/'+encodeURIComponent({json.dumps(book)})+'/{ch}'+(/^\\d+$/.test(v||'')?'/'+v+'/s':'');"
                  "return '../../../'+h})()")
            written.append(page(out, f"read/{book_slug(book)}/{ch}/", f"{book} {ch}",
                                f"Read {book} {ch} in BibleChat, a free Bible app: the verses, the Hebrew and Greek words, cross-references. No sign-up.",
                                OG_READ, "../../../", "A Bible chapter", "📖 Read it in BibleChat", app_js=js))
    return written


# 🌍 the same pages in Spanish and German: pray/<id>/es/, p/<id>/de/ ... A share made with the app in that language links
# here (paths.js linkOf), so the preview in Messages, WhatsApp or Facebook is in that language, and the app opens in it.
LANG = {
    "es": {"books": "spa", "prayer": "Una oración", "pray": "🙏 Órala en BibleChat", "word": "oración", "a_prayer": "una oración",
           "bible_prayer": "Una oración que la Biblia misma registra", "and_more": "y más",
           "small": "{kind} en BibleChat. Gratis, sin registrarse, nada que instalar.",
           "study": "Un estudio bíblico guiado", "start": "📜 Empezar este estudio"},
    "de": {"books": "deu", "prayer": "Ein Gebet", "pray": "🙏 Bete es in BibleChat", "word": "gebet", "a_prayer": "ein Gebet",
           "bible_prayer": "Ein Gebet, das die Bibel selbst überliefert", "and_more": "und mehr",
           "small": "{kind} in BibleChat. Kostenlos, ohne Anmeldung, nichts zu installieren.",
           "study": "Eine geführte Bibelstudie", "start": "📜 Diese Studie beginnen"},
}


def ref_in(lang: str, ref: str, books: dict) -> str:
    m = re.match(r"^(.+?) (\d.*)$", ref)
    return (books.get(m.group(1), m.group(1)) + " " + m.group(2) if m else ref).replace("-", "–")


def language_pages(out: str, web: str, paths: list, prayers: dict, images: dict) -> list[str]:
    with open(os.path.join(ROOT, "bibleask", "data", "booknames.json"), encoding="utf-8") as f:
        names = json.load(f)
    written = []
    for lang, L in LANG.items():
        books = names.get(L["books"], {})
        tr_file = os.path.join(web, f"prayers.{lang}.json")
        tr = {}
        if os.path.exists(tr_file):
            with open(tr_file, encoding="utf-8") as f:
                tr = json.load(f).get("prayers", {})
        small = L["small"].format(kind=L["prayer"])
        for p in prayers["prayers"]:
            t = tr.get(p["id"])
            if not t:
                continue
            rs = [ref_in(lang, r, books) for r in p.get("refs", [])]
            refs = "; ".join(rs[:2]) + (f" {L['and_more']}" if len(rs) > 2 else "")
            desc = f"{short(t['text'][0], 170)} ({refs})" if t.get("text") else f"{L['bible_prayer']}: {refs}."
            img = next((images[x] for x in p.get("paths", []) if x in images), OG_PRAYERS)
            title = t["title"] if L["word"] in t["title"].lower() else f"{t['title']}: {L['a_prayer']}"
            written.append(page(out, f"pray/{p['id']}/{lang}/", title, desc, img, f"../../../?lang={lang}#/prayers/{p['id']}",
                                L["prayer"], L["pray"], lang, small))
        for p in paths:
            t = (p.get("i18n") or {}).get(lang)
            if not t:
                continue
            written.append(page(out, f"p/{p['id']}/{lang}/", t["title"], t.get("share") or t.get("opening_question", ""), images.get(p["id"], OG_PATHS),
                                f"../../../?lang={lang}#/path/{p['id']}/1", L["study"], L["start"], lang, L["small"].format(kind=L["study"])))
    return written


if __name__ == "__main__":
    n = write_share_pages(sys.argv[1])
    print(f"share pages: {len(n)}")
