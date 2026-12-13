"""
PC -> iPhone over Wi-Fi.

iToWin serves a small page on the home network. The iPhone opens it from a QR code and can:
  * "Save all": one download, which opens into a folder in the Files app; from there
    Select All -> Share -> Save Images puts the photos in the Photos app.
  * Save one photo: press and hold it -> Save to Photos.
  * Other files (PDFs, documents, music) stay in the Files app.
Nothing is written to the iPhone behind Apple's back, so the Photos library stays healthy.
"""
from __future__ import annotations

import html
import io
import json
import os
import secrets
import shutil
import tempfile
import threading
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, quote, urlparse

from PIL import Image, ImageOps

from .pipeline import HEIC_OK, human  # noqa: F401  (HEIC_OK makes sure the HEIC opener is registered)
from .wifi import lan_ips

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".gif", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXT = {".mov", ".mp4", ".m4v", ".3gp"}
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".heic": "image/heic",
        ".heif": "image/heif", ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
        ".tif": "image/tiff", ".tiff": "image/tiff", ".mov": "video/quicktime", ".mp4": "video/mp4",
        ".m4v": "video/x-m4v", ".3gp": "video/3gpp", ".pdf": "application/pdf", ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4", ".txt": "text/plain", ".zip": "application/zip"}


def kind_of(p: Path) -> str:
    e = p.suffix.lower()
    return "image" if e in IMAGE_EXT else "video" if e in VIDEO_EXT else "file"


def collect(paths: list[str]) -> list[Path]:
    """Expand chosen files and folders into a flat, de-duplicated list of files."""
    out, seen = [], set()
    for raw in paths:
        p = Path(raw)
        items = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p]
        for x in items:
            if x.name.startswith(".") or "$RECYCLE.BIN" in x.parts or not x.is_file():
                continue
            k = str(x.resolve()).lower()
            if k not in seen:
                seen.add(k)
                out.append(x)
    return out


class ShareServer:
    def __init__(self, files: list[Path], on_event: Callable[[str, int], None], port: int = 8090):
        self.files = list(files)
        self.on_event = on_event
        self.port = port
        self.token = secrets.token_hex(3)
        self.server: Optional[ThreadingHTTPServer] = None
        self.zip_path: Optional[Path] = None
        self.zip_ready = threading.Event()
        self.zip_error = ""
        self.saved = 0
        self._thumbs: dict[int, bytes] = {}
        self._tmp = Path(tempfile.mkdtemp(prefix="itowin-share-"))
        self._lock = threading.Lock()
        self.total_bytes = sum(f.stat().st_size for f in self.files if f.exists())

    @property
    def urls(self) -> list[str]:
        return [f"http://{ip}:{self.port}/?t={self.token}" for ip in lan_ips()]

    def start(self) -> None:
        handler = _make_handler(self)
        last = None
        for port in range(self.port, self.port + 20):
            try:
                self.server = ThreadingHTTPServer(("0.0.0.0", port), handler)
                self.port = port
                break
            except OSError as e:
                last = e
        if not self.server:
            raise OSError(f"No free network port found ({last})")
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        threading.Thread(target=self._build_zip, daemon=True).start()

    def stop(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        shutil.rmtree(self._tmp, ignore_errors=True)

    # one stored (uncompressed) zip: photos are already compressed, so this is fast
    def _build_zip(self) -> None:
        try:
            zp = self._tmp / f"iToWin {datetime.now():%Y-%m-%d %H%M}.zip"
            used = set()
            with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
                for f in self.files:
                    if not self.server:
                        return
                    name, n = f.name, 2
                    while name.lower() in used:
                        name = f"{f.stem}_{n}{f.suffix}"
                        n += 1
                    used.add(name.lower())
                    z.write(f, name)
            self.zip_path = zp
        except Exception as e:  # pragma: no cover
            self.zip_error = str(e)
        finally:
            self.zip_ready.set()

    def thumb(self, i: int) -> bytes:
        with self._lock:
            if i in self._thumbs:
                return self._thumbs[i]
        with Image.open(self.files[i]) as im:
            im = ImageOps.exif_transpose(im)
            im.thumbnail((360, 360))
            buf = io.BytesIO()
            im.convert("RGB").save(buf, "JPEG", quality=78)
        data = buf.getvalue()
        with self._lock:
            self._thumbs[i] = data
        return data

    def count(self, n: int) -> None:
        with self._lock:
            self.saved += n
        self.on_event("saved", self.saved)


# ------------------------------------------------------------------ pages
CSS = """
:root{--teal:#10B8B1;--teal2:#0E9F99;--amber:#F6A62B;--bg:#F5F7F7;--card:#fff;--line:#E3E8E8;--text:#0F1B1D;--muted:#5B6B6E}
@media (prefers-color-scheme:dark){:root{--bg:#0D1314;--card:#152022;--line:#22302F;--text:#E8F0F0;--muted:#93A4A6}}
*{box-sizing:border-box}body{font-family:Manrope,-apple-system,system-ui,sans-serif;margin:0;padding:24px 18px 48px;background:var(--bg);color:var(--text)}
.top{display:flex;align-items:center;gap:10px;margin-bottom:22px}
.logo{width:36px;height:36px;border-radius:10px;background:var(--teal);display:grid;place-items:center;color:#fff;font-weight:800;font-size:15px}
.name{font-weight:800;font-size:18px;line-height:1}.by{font-size:12px;color:var(--muted)}
h1{font-size:26px;line-height:1.2;margin:0 0 6px;letter-spacing:-.3px}
p{color:var(--muted);margin:0 0 18px;line-height:1.5;font-size:15px}
.btn{display:block;width:100%;text-align:center;background:var(--teal);color:#fff;padding:18px;border:0;border-radius:16px;font-size:18px;font-weight:700;text-decoration:none;font-family:inherit}
.btn.off{background:var(--line);color:var(--muted);pointer-events:none}
.btn.gray{background:var(--card);color:var(--text);border:1px solid var(--line);font-size:15px;padding:14px;margin-top:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:18px;margin:16px 0}
.steps{counter-reset:s;list-style:none;padding:0;margin:0}
.steps li{counter-increment:s;position:relative;padding:0 0 14px 44px;line-height:1.45;font-size:15px}
.steps li:before{content:counter(s);position:absolute;left:0;top:-3px;width:30px;height:30px;border-radius:15px;background:rgba(16,184,177,.14);color:var(--teal2);font-weight:800;display:grid;place-items:center}
.label{font-size:12px;font-weight:700;color:var(--muted);letter-spacing:.6px;margin:26px 0 10px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.grid a{position:relative;aspect-ratio:1;border-radius:10px;overflow:hidden;background:var(--card);border:1px solid var(--line);display:grid;place-items:center;text-decoration:none;color:var(--muted);font-size:12px;font-weight:700}
.grid img{width:100%;height:100%;object-fit:cover}
.tag{position:absolute;bottom:6px;left:6px;background:rgba(0,0,0,.55);color:#fff;border-radius:6px;padding:2px 6px;font-size:11px}
.tip{font-size:14px;background:rgba(246,166,43,.14);border-radius:14px;padding:14px;line-height:1.5}
.tip b{color:#B87410}@media (prefers-color-scheme:dark){.tip b{color:var(--amber)}}
.full{width:100%;border-radius:16px;display:block;margin:8px 0 16px;background:#000}
a.back{color:var(--teal2);font-weight:700;text-decoration:none;display:inline-block;margin-bottom:14px}
"""

HEAD = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" '
        'content="width=device-width,initial-scale=1"><title>iToWin</title><style>' + CSS + '</style></head><body>'
        '<div class="top"><div class="logo">i&rarr;</div><div><div class="name">iToWin</div>'
        '<div class="by">by Civora</div></div></div>')


def page_index(s: ShareServer) -> str:
    t = s.token
    n = len(s.files)
    tiles = []
    for i, f in enumerate(s.files):
        k = kind_of(f)
        if k == "image":
            inner = f'<img loading="lazy" src="/thumb/{i}?t={t}" alt="">'
        else:
            inner = html.escape(f.suffix.upper().lstrip(".") or "FILE")
        tag = '<span class="tag">Video</span>' if k == "video" else ""
        tiles.append(f'<a href="/view/{i}?t={t}">{inner}{tag}</a>')
    return HEAD + f"""
<h1>From your PC</h1>
<p>{n} item{'s' if n != 1 else ''} &middot; {human(s.total_bytes)}</p>
<a id="all" class="btn off" href="/all.zip?t={t}">Getting ready&hellip;</a>
<div class="card">
  <ol class="steps">
    <li>Tap <b>Save all</b>, then <b>Download</b>.</li>
    <li>Open the <b>Files</b> app &rsaquo; <b>Downloads</b>, and tap the file. It opens into a folder.</li>
    <li>Open that folder, tap <b>&middot;&middot;&middot;</b> &rsaquo; <b>Select</b> &rsaquo; <b>Select All</b>.</li>
    <li>Tap <b>Share</b> &rsaquo; <b>Save Images</b>. Your photos are now in the Photos app.</li>
  </ol>
  <div class="tip"><b>Documents and music</b> stay in the Files app, ready to open.</div>
</div>
<div class="label">OR SAVE ONE AT A TIME</div>
<div class="grid">{''.join(tiles)}</div>
<script>
async function poll(){{try{{const r=await fetch('/status?t={t}');const j=await r.json();
 const a=document.getElementById('all');
 if(j.ready){{a.classList.remove('off');a.textContent='Save all to iPhone';return}}
 if(j.error){{a.textContent='Save all is unavailable';return}}}}catch(e){{}}setTimeout(poll,800)}}
poll();
</script></body></html>"""


def page_view(s: ShareServer, i: int) -> str:
    t, f = s.token, s.files[i]
    k = kind_of(f)
    src = f"/file/{i}?t={t}&inline=1"
    dl = f'<a class="btn gray" href="/file/{i}?t={t}">Download</a>'
    if k == "image":
        body = (f'<img class="full" src="{src}" alt="">'
                '<div class="tip"><b>Press and hold the photo</b>, then tap <b>Save to Photos</b>.</div>' + dl)
    elif k == "video":
        body = (f'<video class="full" src="{src}" controls playsinline></video>'
                '<div class="tip">Tap <b>Download</b>, then in the Files app tap <b>Share</b> &rsaquo; '
                '<b>Save Video</b>.</div>' + dl)
    else:
        body = (f'<div class="card"><b>{html.escape(f.name)}</b><br><span style="color:var(--muted)">'
                f'{human(f.stat().st_size)}</span></div>'
                f'<a class="btn" href="/file/{i}?t={t}">Download</a>'
                '<p style="margin-top:12px">It will be saved in the Files app &rsaquo; Downloads.</p>')
    return HEAD + f'<a class="back" href="/?t={t}">&larr; All items</a>' \
                  f'<h1 style="font-size:20px;word-break:break-all">{html.escape(f.name)}</h1>{body}</body></html>'


# ------------------------------------------------------------------ http
def _make_handler(s: ShareServer):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="text/html; charset=utf-8"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if q.get("t", [""])[0] != s.token:
                return self._send(403, "Wrong link. Scan the code shown in iToWin on your PC.", "text/plain")
            parts = u.path.strip("/").split("/")
            try:
                if u.path == "/":
                    return self._send(200, page_index(s))
                if u.path == "/status":
                    return self._send(200, json.dumps({"ready": s.zip_ready.is_set() and bool(s.zip_path),
                                                       "error": s.zip_error}), "application/json")
                if u.path == "/all.zip":
                    if not s.zip_path:
                        return self._send(503, "Still getting ready. Try again in a moment.", "text/plain")
                    ok = self._stream(s.zip_path, attach=s.zip_path.name)
                    if ok:
                        s.count(len(s.files))
                    return
                if len(parts) == 2 and parts[1].isdigit() and int(parts[1]) < len(s.files):
                    i = int(parts[1])
                    if parts[0] == "thumb":
                        return self._send(200, s.thumb(i), "image/jpeg")
                    if parts[0] == "view":
                        return self._send(200, page_view(s, i))
                    if parts[0] == "file":
                        inline = q.get("inline", ["0"])[0] == "1"
                        ok = self._stream(s.files[i], attach=None if inline else s.files[i].name)
                        if ok and not inline:
                            s.count(1)
                        return
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception as e:
                return self._send(500, f"Sorry, something went wrong: {e}", "text/plain")
            self._send(404, "Not found", "text/plain")

        def _stream(self, path: Path, attach: Optional[str]) -> bool:
            """Send a file, supporting Range so Safari can play videos. True if fully sent."""
            size = path.stat().st_size
            start, end = 0, size - 1
            rng = self.headers.get("Range", "")
            partial = rng.startswith("bytes=")
            if partial:
                a, _, b = rng[6:].split(",")[0].partition("-")
                if a:
                    start = int(a)
                    end = int(b) if b else size - 1
                else:
                    start = max(0, size - int(b))
                end = min(end, size - 1)
                if start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return False
            length = end - start + 1
            self.send_response(206 if partial else 200)
            self.send_header("Content-Type", MIME.get(path.suffix.lower(), "application/octet-stream"))
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            if partial:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            if attach:
                self.send_header("Content-Disposition",
                                 f"attachment; filename*=UTF-8''{quote(attach)}")
            self.end_headers()
            if self.command == "HEAD":
                return False
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    left = length
                    while left > 0:
                        chunk = f.read(min(left, 1 << 20))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
                return left == 0 and not partial and start == 0
            except (BrokenPipeError, ConnectionResetError):
                return False

    return H
