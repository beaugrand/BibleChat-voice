"""✨ The whole phone app, inside the computer app (served at /app/).

The app's own files (the web/ folder) come with the program. The big parts (the free Bibles, study data, the page
reader, the voice engine, the news picks) are not packed in: they are fetched from the published phone site the
first time they are needed and kept on this computer, so they work without internet after that. Nothing about the
person is sent; these are plain downloads.
"""
from __future__ import annotations

import os
import re
import tempfile
import urllib.request
from typing import Optional

from . import storage

UPSTREAM = "https://beaugrand.github.io/BibleChat-voice/"
_REMOTE = re.compile(r"(data|ocr|ort)/.+|news\.json")
_SAFE = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9._-]*/)*[A-Za-z0-9_-][A-Za-z0-9._-]*")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
         ".json": "application/json", ".webmanifest": "application/manifest+json", ".css": "text/css; charset=utf-8",
         ".wasm": "application/wasm", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
         ".txt": "text/plain; charset=utf-8"}
# the computer app quits when no page has asked for it for a while, so this page says it is open, and leads back
EXTRA = (b'<a href="/" style="position:fixed;left:8px;top:8px;z-index:2147483647;background:#1f2937;color:#fff;'
         b'padding:6px 10px;border-radius:999px;font:13px system-ui;text-decoration:none;opacity:.85">'
         b'\xe2\x80\xb9 Computer chat</a>'
         b'<script>(function(){var p=function(){fetch("/api/ping").catch(function(){})};p();setInterval(p,20000)})()</script>')


def _cache_dir() -> str:
    return os.path.join(storage.data_dir(), "phone-cache")


def _read(path: str) -> Optional[bytes]:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _download(url: str) -> bytes:
    from .llm import _open
    with _open(url) as r:
        return r.read()


def _remote(rel: str) -> Optional[bytes]:
    """Fresh from the phone site when online (and kept), the kept copy otherwise."""
    kept = os.path.join(_cache_dir(), *rel.split("/"))
    try:
        body = _download(UPSTREAM + rel)
    except Exception:
        return _read(kept)
    try:   # written aside first, so a half-written file is never used
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(kept))
        with os.fdopen(fd, "wb") as f:
            f.write(body)
        os.replace(tmp, kept)
    except OSError:
        pass
    return body


def get(rel: str, web: str) -> Optional[tuple]:
    """(body, content type) for /app/<rel>, or None."""
    rel = rel or "index.html"
    if not _SAFE.fullmatch(rel):
        return None
    ext = os.path.splitext(rel)[1].lower()
    if ext == ".py":
        return None
    body = _read(os.path.join(web, *rel.split("/")))
    if body is None and _REMOTE.fullmatch(rel):
        body = _remote(rel)
    if body is None:
        return None
    if rel == "index.html":
        body = body.replace(b"</body>", EXTRA + b"</body>", 1) if b"</body>" in body else body + EXTRA
    return body, TYPES.get(ext, "application/octet-stream")
