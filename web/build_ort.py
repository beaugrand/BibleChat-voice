"""Puts the ONNX Runtime engine (onnxruntime-web, MIT) into the phone site, for the 🗣 downloaded voice (web/supertonic.js).

The phone never fetches the engine from anyone else: this script downloads the npm package once, at build time, checks it
against its pinned SHA-256, and copies only the files the phone needs into OUT/ort/:

    ort/ort.wasm.min.js                  the library the page loads
    ort/ort-wasm-simd-threaded.mjs       its small helper script
    ort/ort-wasm-simd-threaded.wasm      the engine (WebAssembly, about 12 MB)
    ort/LICENSES.txt                     the license

The voice model itself (about 400 MB) is NOT part of the site: the phone downloads it on tap (see web/supertonic.js).

Usage:  python web/build_ort.py OUT_DIR [--src FOLDER_WITH_THE_TGZ_FILE]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import sys
import tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ocr  # same download and check routine as the Bible Lens page reader

PACKAGES = [
    ("onnxruntime-web", "1.23.2", "onnxruntime-web-1.23.2.tgz",
     "0b8707d7efab9a2bea63564d66cad79e897cfd0bd627e5ae000488ffc1c45c7d", "MIT"),
]
FILES = [
    "package/dist/ort.wasm.min.js",
    "package/dist/ort-wasm-simd-threaded.mjs",
    "package/dist/ort-wasm-simd-threaded.wasm",
]
LICENSE_FILES = ["package/LICENSE", "package/ThirdPartyNotices.txt"]


def build(out: str, src: str | None = None) -> list[str]:
    pkg, ver, tgz, sha, lic = PACKAGES[0]
    data = build_ocr.fetch(pkg, tgz, src)
    got = hashlib.sha256(data).hexdigest()
    if got != sha:
        raise SystemExit(f"{pkg} {ver}: the download is not the checked file (SHA-256 {got}, expected {sha}). Stopping.")
    tar = tarfile.open(fileobj=io.BytesIO(data), mode="r:gz")
    base = os.path.join(out, "ort")
    os.makedirs(base, exist_ok=True)
    written = []
    for inner in FILES:
        f = tar.extractfile(inner)
        if f is None:
            raise SystemExit(f"{pkg}: {inner} is missing")
        name = inner.split("/")[-1]
        with open(os.path.join(base, name), "wb") as w:
            w.write(f.read())
        written.append(name)
    parts = ["ONNX Runtime Web for the downloaded voice: third-party files and their license\n",
             "Downloaded at build time by web/build_ort.py from the npm registry, checked against its SHA-256.\n",
             f"- {pkg} {ver} ({lic}) {build_ocr.url(pkg, tgz)} sha256 {sha}\n",
             "\nThe package carries no license file of its own. ONNX Runtime is MIT licensed:\n"
             "Copyright (c) Microsoft Corporation. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated\n"
             "documentation files (the \"Software\"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify,\n"
             "merge, publish, distribute, sublicense, and/or sell copies of the Software, subject to the following condition: the above copyright notice and this\n"
             "permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF\n"
             "ANY KIND. Full text: https://github.com/microsoft/onnxruntime/blob/main/LICENSE\n"]
    for inner in LICENSE_FILES:
        try:
            f = tar.extractfile(inner)
        except KeyError:
            f = None
        if f is not None:
            parts.append(f"\n===== {inner.split('/')[-1]} =====\n\n" + f.read().decode("utf-8", "replace"))
    with open(os.path.join(base, "LICENSES.txt"), "w", encoding="utf-8") as w:
        w.write("".join(parts))
    written.append("LICENSES.txt")
    return written


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--src", help="folder that already holds the .tgz file (skips downloading)")
    a = ap.parse_args()
    for name in build(a.out, a.src):
        print(f"ort/{name}  {os.path.getsize(os.path.join(a.out, 'ort', name)) // 1024} KB")


if __name__ == "__main__":
    sys.exit(main())
