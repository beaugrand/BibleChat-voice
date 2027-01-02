"""Builds the printed book "Walking with Yeshua" from the study paths and prayers as they are now.

    python packaging/build_book.py OUT_DIR            writes the print PDF, a 2-sheet test PDF, the EPUB,
                                                      book.json and bookpages.json
    python packaging/build_book.py OUT_DIR --epub     only the EPUB (no browser needed)

The publish workflow runs it on every publish, so the download always holds the current studies and prayers.
The layout is the one Hans printed on 27 December 2026: half-letter pages (5.5 x 8.5 in), two on each landscape
Letter side, inner margin 0.79 in and outer 0.55 in, to print both sides flipping on the SHORT edge (Hans, 1 January 2027).
Cut every sheet down the middle and put the left stack on top of the right.
Verses are from the Yahweh Edition with Yeshua's words in red; the Friday night Bible study (Daniel) stays out.
Verse text comes only from the Bible files. Study notes are printed as the app has them (they quote the KJV).
PDF needs: playwright (with chromium), pypdf and pypdfium2.
"""
from __future__ import annotations

import base64
import datetime
import glob
import html
import json
import os
import re
import sys
import urllib.parse
import uuid
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_paths import parse_ref                      # noqa: E402
from bibleask.loaders import load_bible, _USFX_NAME    # noqa: E402

WEB = os.path.join(ROOT, "web")
SITE = "https://beaugrand.github.io/BibleChat-voice/"
LEFT_OUT = "Bible Study Groups"      # the Friday night studies
TITLE, SUBTITLE, AUTHOR = "Walking with Yeshua", "Study paths, scripture and prayers", "Hans W. Beaugrand"
NAME = "Walking-with-Yeshua"
WELCOME = ("I made this book because I wanted to go back to the roots of Scripture. I wanted to use today's technology "
           "to look at the original languages, down to the letters themselves, like Paleo Hebrew, Aramaic and Ge'ez. This study "
           "holds the 66 books we have all been handed, and it also makes room for the books of the Ethiopian canon, "
           "because both are dear to my heart. Walk with me, and let's go back to the source.")
HISTORY_TITLE = "The 66 books and the Ethiopian canon"
HISTORY = ("Christians have not all had the same list. In 367, Bishop Athanasius of Alexandria listed the 27 New Testament "
           "books we know today, and councils at Hippo (393) and Carthage (397) accepted them. Their Old Testament also held "
           "some books of the Apocrypha. At the Reformation, Protestants kept 39 Old Testament books, and the Westminster "
           "Confession (1647) names the 66. The Ethiopian Orthodox Church counts 81 books, including Enoch, Jubilees and "
           "Meqabyan. Enoch survives complete only in Ge'ez.")
GIVE = (("Cash App: $HansBeaugrand", "https://cash.app/$HansBeaugrand"),
        ("Venmo: @Hans-Beaugrand", "https://venmo.com/u/Hans-Beaugrand"))
esc = html.escape


def yahweh() -> tuple[dict, dict]:
    """{(book, chapter, verse): text} and {key: [(start, end) of Yeshua's words]} from the Yahweh Edition."""
    with open(os.path.join(ROOT, "bibles", "eng-yahweh-edition.usfx.xml"), encoding="utf-8") as f:
        src = f.read()
    text, red = {}, {}
    for code, body in re.findall(r'<book id="(\w+)">(.*?)</book>', src, re.S):
        if code not in _USFX_NAME:
            continue
        body = re.sub(r"<(f|x|fe)\b[^>]*?(?<!/)>.*?</\1>", "", body, flags=re.S)
        key, buf, spans, wj = None, "", [], False
        for tok in re.split(r"(<[^>]*>)", body):
            if tok.startswith("<"):
                m = re.match(r'<v\b[^>]*bcv="\w+\.(\d+)\.(\d+)"', tok)
                if m:
                    key, buf, spans = (_USFX_NAME[code], int(m[1]), int(m[2])), "", []
                elif tok.startswith("<ve") and key:
                    clean = " ".join(buf.split())
                    text[key] = clean
                    marks = []
                    for piece in spans:
                        p = " ".join(piece.split())
                        at = clean.find(p) if p else -1
                        if at >= 0:
                            marks.append((at, at + len(p)))
                    red[key] = marks
                    key = None
                elif tok.startswith("<wj") and not tok.endswith("/>"):
                    wj = True
                    if key:
                        spans.append("")
                elif tok.startswith("</wj"):
                    wj = False
                elif re.match(r"</?(p|q|b|li)\b", tok) and key:
                    buf += " "
            elif key:
                tok = html.unescape(tok)
                buf += tok
                if wj:
                    if not spans:
                        spans.append("")
                    spans[-1] += tok
    return text, red


class Text:
    def __init__(self) -> None:
        self.y, self.red = yahweh()
        self.other = []
        for label, file in (("Ethiopian Canon", "eng-ethiopian-canon.zefania.xml"), ("Book of Jasher, 1840", "eng-jasher-1840.zefania.xml")):
            d = {}
            for v in load_bible(os.path.join(ROOT, "bibles", file)).verses:
                k = (v.book, v.chapter, v.verse)
                d[k] = d[k] + " " + v.text if k in d else v.text
            self.other.append((label, d))

    def passage(self, ref: str, first_only: bool = False) -> str:
        book, (c1, v1), (c2, v2) = parse_ref(ref)
        def found(d):
            return [k for k in d if k[0] == book and (c1 <= k[1] <= c2 if v1 is None else (c1, v1) <= (k[1], k[2]) <= (c2, v2))]

        # the Yahweh Edition first; a book or verse it lacks comes from the Ethiopian Canon or Jasher, labelled
        for label, d in [("Yahweh Edition", self.y)] + self.other:
            keys = found(d)
            if keys:
                break
        if not keys:     # a gap in a Bible file must not stop the book; say so and print no made-up text
            print(f"build_book: warning, {ref!r} is in no Bible file", file=sys.stderr)
            return f'<div class="passage"><h4>{esc(ref)}</h4><p>Read this passage in your Bible.</p></div>'
        keys.sort()
        if first_only:
            keys, ref = keys[:1], f"{book} {keys[0][1]}:{keys[0][2]}"
        out = []
        for k in keys:
            t, last, parts = d[k], 0, []
            for a, b in (self.red.get(k, []) if d is self.y else []):
                if a >= last:
                    parts += [esc(t[last:a]), f'<span class="red">{esc(t[a:b])}</span>']
                    last = b
            parts.append(esc(t[last:]))
            num = f"{k[1]}:{k[2]}" if c1 != c2 else str(k[2])
            out.append(f"<sup>{num}</sup>&#160;{''.join(parts)}")
        return f'<div class="passage"><h4>{esc(ref)} · {label}</h4><p>{" ".join(out)}</p></div>'


def load():
    with open(os.path.join(WEB, "paths", "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    paths = []
    for item in index:
        if item.get("category") != LEFT_OUT:
            with open(os.path.join(WEB, "paths", item["id"] + ".json"), encoding="utf-8") as f:
                paths.append(json.load(f))
    order = {c: i for i, c in enumerate(dict.fromkeys(["Foundations"] + [p["category"] for p in paths]))}
    paths.sort(key=lambda p: (order[p["category"]], p["id"] != "baptism"))
    with open(os.path.join(WEB, "prayers.json"), encoding="utf-8") as f:
        data = json.load(f)
    kept = {p["id"] for p in paths}
    prayers = [p for p in data["prayers"] if not p.get("paths") or kept & set(p["paths"])]
    return paths, data["categories"], prayers


def closing_ids() -> dict:
    """{study path id: id of its closing prayer}."""
    paths, _categories, prayers = load()
    ids, out = {p["id"] for p in paths}, {}
    for pr in prayers:
        if pr.get("category") == "paths":
            for i in pr.get("paths", []):
                if i in ids:
                    out.setdefault(i, pr["id"])
    return out


def qr(url: str, cls: str = "qr") -> str:
    return f'<span class="{cls}" data-u="{esc(url)}"></span>'


def verse_qr(ref: str) -> str:
    """A code that opens the first verse in the app (King James, as in the printed copy)."""
    book, (c, v), _end = parse_ref(ref)
    return qr(f"{SITE}#/eng-kjv/{urllib.parse.quote(book)}/{c}/{v or 1}/s", "qr side")


def head(left: str, right: str = "") -> str:
    return f'<div class="head"><b>{esc(left)}</b><span>{esc(right)}</span></div>'


def prayer_html(p: dict, T: Text) -> str:
    out = f'<h2>{esc(p["title"])}</h2>'
    if p.get("by"):
        out += f'<p class="small">Recorded in the Bible: {esc(p["by"])}</p>'
    if p.get("text"):
        out += "".join(f'<p class="prayer">{esc(t)}</p>' for t in p["text"])
        out += f'<p class="small">A written prayer is not Scripture. It is drawn from: {esc(" · ".join(p["refs"]))}</p>'
    else:
        out += f'<p class="small">Read {esc(" · ".join(p["refs"]))}</p>' + T.passage(p["refs"][0], True)
    return out


def sections(T: Text, pages: dict, edition: str) -> list[tuple[str, str]]:
    """The book as (id, html) sections; each starts a new page. pages: {id: page number} once they are known."""
    paths, categories, prayers = load()
    num = lambda i: str(pages.get(i, "000"))
    out = [("cover", f'<div class="cover"><h1>{TITLE}</h1><p class="sub">{SUBTITLE}</p><p>{AUTHOR}</p>{qr(SITE)}'
                     f'<p class="small">{len(paths)} study paths / {len(prayers)} prayers<br/>Edition of {edition}</p></div>'),
           ("welcome", f'<h2>Welcome</h2><p>{esc(WELCOME)}</p><p>{AUTHOR}</p><h3>Love Donations</h3>'
                       '<p>If this book has blessed you and you would like to give, you are welcome to. There is no obligation.</p>'
                       '<div class="give">' + "".join(f"<div>{qr(u)}<br/>{esc(n)}</div>" for n, u in GIVE) + "</div>"
                       '<h3>How to use this book</h3><p><b>Grab a pen.</b> Verses are from the Yahweh Edition, with the words of Yeshua in red. '
                       'Each step prints its first verse; read the rest of the listed passages in your Bible or by the code. '
                       'Books outside the 66 come from the Ethiopian Canon or the 1840 Book of Jasher and are labelled. '
                       'Study notes and questions quote the King James wording. Scan a QR code to open the study, verse or prayer in BibleChat.</p>')]
    out.append(("history", f"<h2>{esc(HISTORY_TITLE)}</h2><p>{esc(HISTORY)}</p>"))
    closing = {}
    for pr in prayers:
        if pr.get("category") == "paths":
            for i in pr.get("paths", []):
                closing.setdefault(i, pr)
    closing = {i: pr for i, pr in closing.items() if i in {p["id"] for p in paths}}
    printed = {pr["id"] for pr in closing.values()}
    library = [pr for pr in prayers if pr["id"] not in printed]
    rows = lambda items: "".join(f'<tr><td>{esc(t)}</td><td class="n">{num(i)}</td></tr>' for i, t in items)
    out.append(("contents", "<h2>Contents</h2><h3>Study paths</h3><table>" + rows((p["id"], p["title"]) for p in paths) +
                "</table><h3>Prayers</h3><table>" + rows(("pr-" + p["id"], p["title"]) for p in library) + "</table>"))
    for num_, p in enumerate(paths, 1):
        pid, n = p["id"], len(p["steps"])
        study = f"STUDY {num_:02d}"
        img = ""
        if p.get("image"):
            with open(os.path.join(WEB, "paths", p["image"]), "rb") as f:
                img = f'<img class="pic" alt="" src="data:image/jpeg;base64,{base64.b64encode(f.read()).decode()}"/>'
        refs = list(dict.fromkeys(r for s in p["steps"] for r in s["refs"]))
        out.append((pid, f'{head(study, p["title"])}{img}<h2>{esc(p["title"])}</h2><p><i>{esc(p["opening_question"])}</i></p>'
                         f'<h4>Scripture in this study</h4>{qr(SITE + "p/" + pid + "/", "qr side")}<p class="small">{esc(" · ".join(refs))}</p>'))
        for i, s in enumerate(p["steps"], 1):
            body = head(f"{study} / {i} OF {n}", p["title"]) + f'<h3>{esc(s["question"])}</h3>'
            body += f'<p class="small">Read {esc(" · ".join(s["refs"]))}</p>' + verse_qr(s["refs"][0]) + T.passage(s["refs"][0], True)
            for box in s.get("outside") or []:
                body += f'<div class="outside"><h4>{esc(box["ref"])} · {esc(box["label"])}</h4>' + "".join(
                    f'<p>{esc(x["text"])} <span class="small">({esc(x["name"])})</span></p>' for x in box["texts"]) + "</div>"
            if s.get("facts"):
                body += "<h4>Study notes</h4>" + "".join(
                    f'<p>{esc(f["text"])} <span class="small">({esc("; ".join(f.get("refs", [])))})</span></p>' for f in s["facts"])
            if s.get("apply"):
                body += f'<h4>For me</h4><p><i>{esc(s["apply"])}</i></p>'
            body += '<h4>My response</h4><div class="lines"></div>'
            out.append((f"{pid}--{i}", body))
        if pid in closing:
            out.append((f"{pid}--prayer", head(f"{study} · CLOSING PRAYER", p["title"]) + prayer_html(closing[pid], T)))
        if p.get("remember"):
            out.append((f"{pid}--end", head(f"{study} · LIVING IT OUT", p["title"]) + "<h3>Living it out</h3>" + "".join(
                f'<p>{esc(r["text"])} <span class="small">({esc("; ".join(r["refs"]))})</span></p>' for r in p["remember"]) +
                '<h4>My response</h4><div class="lines"></div>'))
    titles = {c["id"]: c["name"] for c in categories}
    rank = {c["id"]: i for i, c in enumerate(categories)}
    for pr in sorted(library, key=lambda x: rank.get(x["category"], 999)):
        top = head("PRAYERS", titles.get(pr["category"], pr["category"]))
        out.append(("pr-" + pr["id"], top + qr(SITE + "pray/" + pr["id"] + "/", "qr side") + prayer_html(pr, T)))
    return out


# half-letter pages; odd pages are on the right hand, so their inner (binder) margin is on the left
CSS = """@page{size:5.5in 8.5in;margin:.38in .55in .6in .79in}
@page :right{margin:.38in .55in .6in .79in;@bottom-right{content:counter(page);font:bold 8pt 'Liberation Sans',sans-serif}}
@page :left{margin:.38in .79in .6in .55in;@bottom-left{content:counter(page);font:bold 8pt 'Liberation Sans',sans-serif}}
@page :first{@bottom-right{content:""}}
html,body{width:4.16in}body{font:9.6pt/1.32 'Liberation Serif',Georgia,serif;margin:0;color:#111}
section{break-before:page}section:first-of-type{break-before:auto}
h1{font-size:26pt;margin:10px 0}h2{font-size:15pt;margin:8px 0}h3{font-size:11.5pt;margin:8px 0}
h4{font:bold 7pt 'Liberation Sans',sans-serif;text-transform:uppercase;color:#444;margin:10px 0 3px}h2,h3,h4{break-after:avoid}
p{margin:4px 0}.small{font:7.6pt/1.35 'Liberation Sans',sans-serif;color:#333}
.head{display:flex;justify-content:space-between;gap:8px;font:7pt 'Liberation Sans',sans-serif;border-bottom:1.5px solid #555;padding-bottom:5px;margin-bottom:9px}
.passage h4{text-transform:none;color:#111}.passage p{font:italic 11pt/1.3 'Liberation Serif',serif}.red{color:#a3121a}sup{font-size:7pt}
.lines div{border-bottom:1px solid #999;height:.27in;break-inside:avoid}
.cover{text-align:center;padding-top:1.3in}.sub{font-size:13pt;font-style:italic}.pic{display:block;width:100%}
.qr{display:inline-block;width:.75in;height:.75in;margin:6px 0}.qr.side{float:right;margin:2px 0 4px 8px}.side svg,.qr svg{width:100%;height:100%}
.give{display:flex;gap:.5in}table{width:100%;border-collapse:collapse;font-size:8.6pt}td{border-bottom:1px dotted #bbb}td.n{text-align:right;width:.45in}
.outside{border:1px solid #999;padding:0 8px;clear:both}.mark{font-size:1pt;color:#fff;position:absolute}"""


def qr_script() -> str:
    """The app's own QR code generator (MIT, Kazuhiko Arase), read from web/index.html."""
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
        s = f.read()
    a = s.index("/* QR code generator by Kazuhiko Arase")
    return s[a:s.index("</script>", a)] + FINISH


FINISH = """;document.querySelectorAll('.qr').forEach(e=>{const q=qrcode(0,'M');q.addData(e.dataset.u);q.make();
e.innerHTML=q.createSvgTag({cellSize:2,margin:0,scalable:true})});
const PAGE=(8.5-.38-.6)*96, LINE=.27*96;
document.querySelectorAll('.lines').forEach(l=>{const s=l.closest('section');const used=l.getBoundingClientRect().top-s.getBoundingClientRect().top;
const n=Math.floor((PAGE-used%PAGE)/LINE)-1;l.innerHTML='<div></div>'.repeat(Math.max(0,Math.min(n,18)))});"""


def impose(pages_pdf: str, out: str) -> int:
    """Two half-letter pages on each landscape Letter side, ready to print both sides, flip on the short edge.

    Sheet j holds pages 2j+1 and h+2j+1 on the front and 2j+2 and h+2j+2 on the back (h = half the page count),
    so after cutting down the middle the left stack goes on top of the right. Every page stands upright in the file;
    on the back the two halves change places, because turning a sheet on its short edge swaps left and right.
    """
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import ContentStream, DecodedStreamObject, NameObject
    src = PdfReader(pages_pdf)
    n = len(src.pages)
    half = (n + 3) // 4 * 2
    writer = PdfWriter()
    for j in range(half // 2):
        for back in (0, 1):
            sheet = writer.add_blank_page(width=792, height=612)
            pair = (half + 2 * j + 1, 2 * j + 1) if back else (2 * j, half + 2 * j)   # (left, right), counted from 0
            for side, number in enumerate(pair):
                if number < n:
                    sheet.merge_transformed_page(src.pages[number], Transformation().translate(side * 396, 0))
            crop = DecodedStreamObject()     # short cutting marks, top and bottom of the middle
            crop.set_data(b"q 0 0 0 RG 1 w 396 0 m 396 10 l S 396 602 m 396 612 l S Q")
            mark = PdfWriter().add_blank_page(width=792, height=612)
            mark[NameObject("/Contents")] = crop
            sheet.merge_page(mark)
    writer.compress_identical_objects()
    for page in writer.pages:
        page.compress_content_streams()
    with open(os.path.join(out, NAME + ".pdf"), "wb") as f:
        writer.write(f)
    test = PdfWriter()
    done = PdfReader(os.path.join(out, NAME + ".pdf"))
    for page in done.pages[:4]:
        test.add_page(page)
    with open(os.path.join(out, NAME + "-test-2-sheets.pdf"), "wb") as f:
        test.write(f)
    return len(done.pages) // 2


def write_pdf(T: Text, out: str, edition: str) -> dict:
    """Two passes: the first finds the page each study and prayer starts on, the second prints those numbers."""
    import pypdfium2
    from playwright.sync_api import sync_playwright
    script, pages = qr_script(), {}
    target = os.path.join(out, "pages.tmp.pdf")
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for _ in range(2):
            parts = sections(T, pages, edition)
            marks = {f"Q{i:04d}Q": sid for i, (sid, _h) in enumerate(parts) if "--" not in sid or sid.endswith("--prayer")}
            rev = {v: k for k, v in marks.items()}
            body = "".join(f'<section>{f"<span class=mark>{rev[sid]}</span>" if sid in rev else ""}{h}</section>' for sid, h in parts)
            page = browser.new_page()
            page.set_content(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}<script>{script}</script>",
                             wait_until="load", timeout=600000)
            page.pdf(path=target, prefer_css_page_size=True)
            page.close()
            doc = pypdfium2.PdfDocument(target)
            found = {}
            for n in range(len(doc)):
                for m in re.findall(r"Q\d{4}Q", doc[n].get_textpage().get_text_range()):
                    found.setdefault(marks.get(m), n + 1)
            total = len(doc)
            doc.close()
            missing = set(marks.values()) - set(found)
            if missing:
                raise SystemExit(f"build_book: no page found for {sorted(missing)[:5]}")
            pages = {k: v for k, v in found.items() if "--" not in k}
        browser.close()
    book_pages = {"paths": {k: v for k, v in pages.items() if not k.startswith("pr-") and k not in ("cover", "welcome", "history", "contents")},
                  "prayers": {k[3:]: v for k, v in pages.items() if k.startswith("pr-")}}
    for pid, prayer_id in closing_ids().items():
        if pid + "--prayer" in found:
            book_pages["prayers"][prayer_id] = found[pid + "--prayer"]
    with open(os.path.join(out, "bookpages.json"), "w", encoding="utf-8") as f:
        json.dump(book_pages, f)
    sheets = impose(target, out)
    os.remove(target)
    return {"pages": total, "sheets": sheets, "test": NAME + "-test-2-sheets.pdf"}


def write_epub(T: Text, out: str, edition: str) -> None:
    parts = sections(T, {}, edition)
    names = [f"s{i:04d}.xhtml" for i in range(len(parts))]

    def xhtml(body: str, title: str) -> str:
        body = re.sub(r'<span class="qr(?: side)?" data-u="([^"]*)"></span>', r'<p><a href="\1">Open in BibleChat</a></p>', body)
        body = re.sub(r'<td class="n">\d+</td>', "", body)
        return ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml"><head>'
                f'<title>{esc(title)}</title><link rel="stylesheet" href="book.css"/></head><body>{body}</body></html>')

    toc = []
    for name, (sid, h) in zip(names, parts):
        m = re.search(r"<h[12]>(.*?)</h[12]>", h)
        if m and "--" not in sid:
            toc.append(f'<li><a href="{name}">{m[1]}</a></li>')
    nav = ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" '
           'xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol>'
           + "".join(toc) + "</ol></nav></body></html>")
    items = "".join(f'<item id="i{i}" href="{n}" media-type="application/xhtml+xml"/>' for i, n in enumerate(names))
    spine = "".join(f'<itemref idref="i{i}"/>' for i in range(len(names)))
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    opf = ('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
           f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, SITE)}</dc:identifier>'
           f'<dc:title>{TITLE}</dc:title><dc:creator>{AUTHOR}</dc:creator><dc:language>en</dc:language><meta property="dcterms:modified">{stamp}</meta></metadata>'
           '<manifest><item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>'
           f'<item id="css" href="book.css" media-type="text/css"/>{items}</manifest><spine>{spine}</spine></package>')
    with zipfile.ZipFile(os.path.join(out, NAME + ".epub"), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        z.writestr("OEBPS/book.opf", opf)
        z.writestr("OEBPS/nav.xhtml", nav)
        z.writestr("OEBPS/book.css", ".red{color:#a3121a}.small,.head{font-size:.8em}.head span{margin-left:1em}img{max-width:100%}.lines{display:none}.mark{display:none}")
        for name, (sid, h) in zip(names, parts):
            z.writestr("OEBPS/" + name, xhtml(h, sid))


def main() -> None:
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    edition = datetime.date.today().strftime("%d %B %Y").lstrip("0")
    T = Text()
    write_epub(T, out, edition)
    info = {"edition": edition, "epub": NAME + ".epub"}
    if "--epub" not in sys.argv:
        info.update(write_pdf(T, out, edition), pdf=NAME + ".pdf")
    for k in ("pdf", "epub"):
        if k in info:
            info[k + "_mb"] = round(os.path.getsize(os.path.join(out, info[k])) / 1e6, 1)
    with open(os.path.join(out, "book.json"), "w", encoding="utf-8") as f:
        json.dump(info, f)
    print("build_book:", info)


if __name__ == "__main__":
    main()
