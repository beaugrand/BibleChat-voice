"""Puts the 📷 Bible Lens page reader (Tesseract.js) into the phone site, so the phone never fetches it from anyone else.

Tesseract.js normally downloads its worker, its WebAssembly engine and its English language file from a CDN
(cdn.jsdelivr.net). Bible Lens must not do that: the photo and its words stay on the phone. So this script downloads
the three npm packages once, at build time, checks each against its pinned SHA-256, and copies only the files the phone
needs into OUT/ocr/:

    ocr/tesseract.min.js          the library the page loads (web/lens.js)
    ocr/worker.min.js             the reader that runs in the background
    ocr/core/tesseract-core-*-lstm.wasm.js   the Tesseract engine (WebAssembly); the phone picks the one it can run
    ocr/lang/eng.traineddata.gz   English (tessdata "best_int": accurate and small)
    ocr/LICENSES.txt              the licenses of all of the above (Apache 2.0; the language package MIT)

The phone downloads about 7 MB of this the first time Bible Lens is used; the service worker (web/sw.js) then keeps it.

Usage:  python web/build_ocr.py OUT_DIR [--src FOLDER_WITH_THE_THREE_TGZ_FILES]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import sys
import tarfile
import time
import urllib.request

REGISTRY = "https://registry.npmjs.org/"
# (package, version, tarball name, SHA-256 of the tarball, license). Checked 2 December 2026.
PACKAGES = [
    ("tesseract.js", "7.0.0", "tesseract.js-7.0.0.tgz",
     "9a93bf51c3387f945d10a24bf8b3a4bf2e45c7c7161b8242aafbaf9d3c4b606a", "Apache-2.0"),
    ("tesseract.js-core", "7.0.0", "tesseract.js-core-7.0.0.tgz",
     "ba584355515eaff877552022853c0e71f2cb70466e759d1d6940484929718ee0", "Apache-2.0"),
    ("@tesseract.js-data/eng", "1.0.0", "eng-1.0.0.tgz",
     "c9bddf2e2f0a214ac7918f3f4a3caf45e09ce8674fe26662ae7787ac8927f7bb", "MIT (the language data itself: Apache-2.0, tesseract-ocr/tessdata)"),
]
# what goes where: (package, path inside the tarball, path under ocr/)
FILES = [
    ("tesseract.js", "package/dist/tesseract.min.js", "tesseract.min.js"),
    ("tesseract.js", "package/dist/worker.min.js", "worker.min.js"),
    ("tesseract.js-core", "package/tesseract-core-relaxedsimd-lstm.wasm.js", "core/tesseract-core-relaxedsimd-lstm.wasm.js"),
    ("tesseract.js-core", "package/tesseract-core-simd-lstm.wasm.js", "core/tesseract-core-simd-lstm.wasm.js"),
    ("tesseract.js-core", "package/tesseract-core-lstm.wasm.js", "core/tesseract-core-lstm.wasm.js"),
    ("@tesseract.js-data/eng", "package/4.0.0_best_int/eng.traineddata.gz", "lang/eng.traineddata.gz"),
]
LICENSE_FILES = [
    ("tesseract.js", "package/dist/tesseract.min.js.LICENSE.txt"),
    ("tesseract.js", "package/dist/worker.min.js.LICENSE.txt"),
    ("tesseract.js-core", "package/LICENSE"),
]


def url(pkg: str, tgz: str) -> str:
    return f"{REGISTRY}{pkg}/-/{tgz}"


def fetch(pkg: str, tgz: str, src: str | None) -> bytes:
    if src:
        with open(os.path.join(src, tgz), "rb") as f:
            return f.read()
    last = None
    for t in range(4):
        if t:
            time.sleep(2 ** t)
        try:
            with urllib.request.urlopen(url(pkg, tgz), timeout=120) as r:
                return r.read()
        except OSError as e:
            last = e
    raise SystemExit(f"Could not download {pkg}: {last}")


def build(out: str, src: str | None = None, packages=PACKAGES) -> list[str]:
    tars = {}
    for pkg, ver, tgz, sha, _lic in packages:
        data = fetch(pkg, tgz, src)
        got = hashlib.sha256(data).hexdigest()
        if got != sha:
            raise SystemExit(f"{pkg} {ver}: the download is not the checked file (SHA-256 {got}, expected {sha}). Stopping.")
        tars[pkg] = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    base = os.path.join(out, "ocr")
    written = []
    for pkg, inner, dest in FILES:
        f = tars[pkg].extractfile(inner)
        if f is None:
            raise SystemExit(f"{pkg}: {inner} is missing")
        path = os.path.join(base, *dest.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as w:
            w.write(f.read())
        written.append(dest)
    parts = ["Bible Lens page reader: third-party files and their licenses\n",
             "Downloaded at build time by web/build_ocr.py from the npm registry, each checked against its SHA-256.\n"]
    for pkg, ver, tgz, sha, lic in packages:
        parts.append(f"- {pkg} {ver} ({lic}) {url(pkg, tgz)} sha256 {sha}\n")
    for pkg, inner in LICENSE_FILES:
        f = tars[pkg].extractfile(inner)
        if f is not None:
            parts.append(f"\n===== {pkg}: {inner.split('/')[-1]} =====\n\n" + f.read().decode("utf-8", "replace"))
    with open(os.path.join(base, "LICENSES.txt"), "w", encoding="utf-8") as w:
        w.write("".join(parts))
    written.append("LICENSES.txt")
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--src", help="folder that already holds the three .tgz files (skips downloading)")
    a = ap.parse_args()
    for name in build(a.out, a.src):
        p = os.path.join(a.out, "ocr", *name.split("/"))
        print(f"ocr/{name}  {os.path.getsize(p) // 1024} KB")


if __name__ == "__main__":
    sys.exit(main())
