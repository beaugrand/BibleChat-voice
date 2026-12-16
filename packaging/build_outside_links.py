"""Builds the data for the rainbow of the writings outside the 66 books.

Writes two files into web/:
  outside-links.json    the hand-made links (read by crossrefs.html?set=outside)
  rainbow-outside.jpg   the picture shown in the study path and used when the rainbow is shared

Every link below was checked word for word when the study path "Writings outside the 66 books"
(packaging/paths/outside-the-66.json) was written. This script checks that each verse still exists,
and refuses to write anything if one does not. Kinds:
  echo     the two passages say the same thing, or one retells the other
  differs  the two passages plainly say different things
  reading  whether they differ depends on how a passage is read (the path shows both readings)

Run:  python packaging/build_outside_links.py
"""
import json, os, re, sys, colorsys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "packaging"))

# (outside writing, passage in the 66 books or in another writing, kind, plain note)
LINKS = [
 ("1 Enoch 1:9", "Jude 1:14-15", "echo", "Enoch's prophecy: the Lord comes with ten thousands of his holy ones to judge all."),
 ("1 Enoch 10:4-6", "Jude 1:6", "echo", "Angels bound in darkness until the judgment of the great day."),
 ("1 Enoch 6:1-2", "Genesis 6:1-2", "echo", "The sons of God, and the daughters of men."),
 ("1 Enoch 6:1-2", "Matthew 22:30", "reading", "Angels who chose wives, and angels who neither marry nor are given in marriage. The path shows both readings."),
 ("Jubilees 4:21-22", "Genesis 5:21-24", "echo", "Enoch walked with God; Jubilees adds that he testified against the Watchers."),
 ("Jubilees 4:15", "Genesis 6:1-2", "echo", "Jubilees names the angels Watchers; Genesis speaks of the sons of God."),
 ("2 Enoch 8:1-3", "2 Corinthians 12:2-4", "echo", "The third heaven and paradise."),
 ("Prayer of Manasseh 1:1-14", "2 Chronicles 33:12-13", "echo", "Manasseh humbled himself and prayed."),
 ("Prayer of Manasseh 1:1-14", "2 Chronicles 33:18-19", "echo", "Chronicles says Manasseh's prayer is written; whether this is that prayer is for the reader to weigh."),
 ("1 Esdras 2:1-4", "Ezra 1:1-3", "echo", "Cyrus's first year and his order to build the house at Jerusalem."),
 ("2 Esdras 13:3", "Daniel 7:13", "echo", "One like a man with the clouds of heaven."),
 ("Tobit 4:15", "Matthew 7:12", "echo", "The same rule: do not do what you hate; do what you would want done."),
 ("Tobit 12:15", "Revelation 8:2", "echo", "Seven angels before God."),
 ("Tobit 12:9", "Ephesians 2:8-9", "reading", "Alms that deliver from death, and salvation by grace not of works. The path shows both readings."),
 ("Judith 9:2-3", "Genesis 34:25", "echo", "Judith prays about Simeon's sword; Genesis tells the deed."),
 ("Judith 9:2-3", "Genesis 49:5-7", "differs", "Judith thanks God for Simeon's sword; Jacob curses Simeon and Levi's anger."),
 ("Esther (Greek) 10:4-6", "Esther 2:17", "echo", "Esther made queen: the dream of the little fountain that became a river."),
 ("Psalm 151 1:1-7", "1 Samuel 16:11-13", "echo", "David the youngest, keeping the sheep."),
 ("Psalm 151 1:6-7", "1 Samuel 17:51", "echo", "David and the Philistine's sword."),
 ("Wisdom 7:25-26", "Hebrews 1:3", "echo", "Brightness and image of God's glory."),
 ("Wisdom 2:12-20", "Matthew 27:41-43", "echo", "The righteous man who trusts God, mocked by the ungodly."),
 ("Wisdom 13:1-5", "Romans 1:20-21", "echo", "God known from the works of creation."),
 ("Sirach 28:2", "Matthew 6:14-15", "echo", "Forgive, and you will be forgiven."),
 ("Sirach 51:23-27", "Matthew 11:28-30", "echo", "The yoke and the rest."),
 ("Sirach 25:24", "Romans 5:12", "reading", "Sin began from a woman, and sin entered by one man. The path shows both readings."),
 ("Sirach 25:24", "1 Timothy 2:14", "reading", "The woman's part in the first sin. The path shows both readings."),
 ("Baruch 1:15-18", "Daniel 9:7-8", "echo", "Righteousness belongs to the Lord, and confusion of face to us."),
 ("Letter of Jeremiah 6:1-2", "Jeremiah 29:1-4", "echo", "A letter to those led captive to Babylon."),
 ("Letter of Jeremiah 6:4-6", "Jeremiah 10:3-5", "echo", "Idols of silver, gold and wood that cannot speak."),
 ("Prayer of Azariah 1:1-3", "Daniel 3:23-25", "echo", "The three men in the fiery furnace."),
 ("Susanna 1:44-45", "Daniel 1:17", "echo", "Daniel, young, given understanding by God."),
 ("Bel and the Dragon 1:36-39", "Daniel 6:22", "echo", "Daniel kept safe in the den of lions."),
 ("Bel and the Dragon 1:31-32", "Daniel 6:18-19", "differs", "Bel says Daniel was in the den six days; Daniel 6 has the king come very early the next morning."),
 ("1 Clement 47:1-3", "1 Corinthians 1:10-12", "echo", "Paul's letter to Corinth, and the names Cephas and Apollos."),
 ("1 Clement 36:2-3", "Hebrews 1:3-4", "echo", "The Son, seen in glory."),
]

REF = re.compile(r"^(.+?) (\d+):(\d+)(?:-(\d+))?$")


def parse(ref):
    m = REF.match(ref)
    if not m:
        raise SystemExit("cannot read the reference: " + ref)
    return m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4) or m.group(3))


def build(check=True):
    import build_paths as bp
    B = bp.Bibles(download=True)
    out, outside_books = [], []
    for a, b, kind, note in LINKS:
        ra, rb = parse(a), parse(b)
        if check:
            for r in (a, b):
                if not B.verses(r):
                    raise SystemExit("this verse is missing from the Bibles: " + r)
        out.append([*ra, *rb, kind, note])
        if ra[0] not in outside_books:
            outside_books.append(ra[0])
    data = {"about": "Hand-made links between the writings outside the 66 books and the Bible. Built by packaging/build_outside_links.py from the study path \"Writings outside the 66 books\".",
            "kinds": {"echo": "Same words or the same story", "differs": "The texts plainly say different things",
                      "reading": "Depends on how a passage is read"},
            "links": out}
    with open(os.path.join(ROOT, "web", "outside-links.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=0, separators=(",", ":"))
    return B, out


def picture(B, links):
    """1200x630 picture of the arcs, in the order of the Ethiopian Canon (like the rainbow page)."""
    from PIL import Image, ImageDraw
    S, W, H = 2, 1200, 630
    books = []
    for (bk, c, v) in B.text["ETH"]:
        if not books or books[-1] != bk:
            books.append(bk)
    chap = {}
    n = 0
    for bk in books:
        for c in sorted({k[1] for k in B.text["ETH"] if k[0] == bk}):
            chap[(bk, c)] = n
            n += 1
    outside = {a[0] for a in links}
    im = Image.new("RGB", (W * S, H * S), (5, 7, 12))
    d = ImageDraw.Draw(im)
    base_y, x0, x1 = int(H * S * 0.78), 30 * S, (W - 30) * S
    x = lambda i: x0 + (i + .5) * (x1 - x0) / n
    for L in links:
        ia, ib = chap.get((L[0], L[1])), chap.get((L[4], L[5]))
        if ia is None or ib is None:
            continue
        kind = L[8]
        col = {"differs": (255, 90, 90), "reading": (255, 190, 80)}.get(kind)
        if col is None:
            r, g, b = colorsys.hsv_to_rgb((266 - 266 * abs(ib - ia) / n) / 360, .85, 1)
            col = (int(r * 255), int(g * 255), int(b * 255))
        xa, xb = sorted((x(ia), x(ib)))
        rad = (xb - xa) / 2
        d.arc([xa, base_y - rad, xb, base_y + rad], 180, 360, fill=col, width=5 * S)
    for bk in books:
        for (b2, c), i in chap.items():
            if b2 == bk:
                col = (255, 215, 106) if bk in outside else (110, 140, 190)
                d.rectangle([x(i) - 1.2 * S, base_y + 6 * S, x(i) + 1.2 * S, base_y + (20 if bk in outside else 12) * S], fill=col)
    im = im.resize((W, H), Image.LANCZOS)
    im.save(os.path.join(ROOT, "web", "rainbow-outside.jpg"), quality=86)


if __name__ == "__main__":
    B, links = build()
    picture(B, links)
    print(len(links), "links written to web/outside-links.json and web/rainbow-outside.jpg")
