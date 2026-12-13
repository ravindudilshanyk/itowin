"""
Wi-Fi receiver: the iPhone opens a page in Safari and sends photos to this PC
over the local network. No internet or mobile data is used.
"""
from __future__ import annotations

import json
import secrets
import socket
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

from .pipeline import ExistingIndex, Manifest, place_file, safe_name, tmp_dir

PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>iToWin</title>
<style>
  :root{--teal:#10B8B1;--teal2:#0E9F99;--amber:#F6A62B;--bg:#F5F7F7;--card:#fff;--line:#E3E8E8;--text:#0F1B1D;--muted:#5B6B6E}
  @media (prefers-color-scheme:dark){:root{--bg:#0D1314;--card:#152022;--line:#22302F;--text:#E8F0F0;--muted:#93A4A6}}
  *{box-sizing:border-box} body{font-family:Manrope,-apple-system,system-ui,sans-serif;margin:0;padding:24px 20px 40px;background:var(--bg);color:var(--text)}
  .top{display:flex;align-items:center;gap:10px;margin-bottom:22px}
  .logo{width:36px;height:36px;border-radius:10px;background:var(--teal);display:grid;place-items:center;color:#fff;font-weight:800;font-size:15px}
  .name{font-weight:800;font-size:18px;line-height:1} .by{font-size:12px;color:var(--muted)}
  h1{font-size:26px;line-height:1.2;margin:0 0 8px;letter-spacing:-.3px} p{color:var(--muted);margin:0 0 20px;line-height:1.5;font-size:15px}
  .btn{display:block;width:100%;text-align:center;background:var(--teal);color:#fff;padding:18px;border:0;border-radius:16px;font-size:18px;font-weight:700;margin-bottom:14px;font-family:inherit}
  .btn:active{background:var(--teal2)} .btn.gray{background:var(--card);color:var(--text);border:1px solid var(--line);font-size:15px;padding:14px}
  input{display:none}
  .card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:18px;margin:16px 0}
  .big{font-size:20px;font-weight:800}
  .bar{height:10px;background:var(--line);border-radius:5px;margin:12px 0;overflow:hidden}
  .bar i{display:block;height:100%;width:0;background:var(--teal);transition:width .2s}
  .muted{color:var(--muted);font-size:14px;line-height:1.5} .err{color:#E5484D;font-size:13px;word-break:break-all;margin:4px 0}
  .tip{font-size:14px;color:var(--text);background:rgba(246,166,43,.14);border-radius:14px;padding:14px;line-height:1.5}
  .tip b{color:#B87410} @media (prefers-color-scheme:dark){.tip b{color:var(--amber)}}
  .count{display:inline-block;background:rgba(16,184,177,.12);color:var(--teal2);font-weight:700;border-radius:999px;padding:4px 12px;font-size:13px}
</style></head><body>
<div class="top"><div class="logo">i&rarr;</div><div><div class="name">iToWin</div><div class="by">by Civora</div></div></div>
<h1>Send your photos to the PC</h1>
<p>Pick a batch, tap Add, and they land on your PC. <span class="count">On PC: <span id="total">...</span></span></p>
<label class="btn">Choose photos<input id="f" type="file" multiple accept="image/*,video/*"></label>
<div class="tip"><b>Quick select:</b> tap one photo, then slide your finger across and down to pick many at once. About 300&ndash;500 per batch works best. Photos already sent are skipped.</div>
<div class="card" id="stat" style="display:none">
  <div class="big" id="head"></div><div class="bar"><i id="bar"></i></div><div class="muted" id="sub"></div>
</div>
<button class="btn gray" id="retry" style="display:none">Retry failed</button>
<div id="errs"></div>
<script>
const T=new URLSearchParams(location.search).get('t')||'', $=id=>document.getElementById(id), PAR=3;
let failed=[], lock=null;
async function total(){try{const r=await fetch('/stats?t='+T);$('total').textContent=(await r.json()).total}catch{}}
total();
async function awake(){try{if('wakeLock' in navigator)lock=await navigator.wakeLock.request('screen')}catch{}}
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&$('stat').style.display!=='none')awake()});
function send(f,prog){return new Promise((res,rej)=>{const x=new XMLHttpRequest();
  x.open('POST','/upload?t='+T+'&name='+encodeURIComponent(f.name)+'&size='+f.size+'&lm='+(f.lastModified||0));
  x.upload.onprogress=e=>prog(e.loaded);x.onload=()=>x.status===200?res():rej(x.responseText||('HTTP '+x.status));
  x.onerror=()=>rej('connection lost');x.send(f);});}
async function run(files){
  $('stat').style.display='block';$('retry').style.display='none';$('errs').innerHTML='';failed=[];await awake();
  $('head').textContent='Checking '+files.length+' photos...';let skip=new Set();
  try{const r=await fetch('/check?t='+T,{method:'POST',body:JSON.stringify(files.map(f=>[f.name,f.size]))});skip=new Set(await r.json())}catch{}
  const todo=files.filter((f,i)=>!skip.has(i)),skipped=files.length-todo.length,tb=todo.reduce((a,f)=>a+f.size,0)||1;
  let db=0,ok=0,idx=0;const live=new Map(),t0=Date.now();
  const draw=()=>{const cur=db+[...live.values()].reduce((a,b)=>a+b,0),s=(Date.now()-t0)/1000,sp=cur/Math.max(s,1),eta=sp>0?Math.round((tb-cur)/sp):0;
    $('bar').style.width=(todo.length?cur/tb*100:100)+'%';$('head').textContent='Sent '+ok+' of '+todo.length;
    $('sub').textContent=(skipped?skipped+' already on PC. ':'')+(sp/1048576).toFixed(1)+' MB/s'+(eta>0?' - about '+(eta>90?Math.round(eta/60)+' min':eta+' s')+' left':'')+(failed.length?' - '+failed.length+' failed':'')};
  async function worker(){while(idx<todo.length){const f=todo[idx++];let t=0;while(true){
    try{await send(f,b=>{live.set(f,b);draw()});ok++;db+=f.size;break}
    catch(e){if(++t>=3){failed.push(f);$('errs').insertAdjacentHTML('beforeend','<div class="err">'+f.name+': '+e+'</div>');break}await new Promise(r=>setTimeout(r,1500))}
    finally{live.delete(f);draw()}}}}
  const tk=setInterval(draw,1000);await Promise.all(Array.from({length:PAR},worker));clearInterval(tk);draw();
  $('head').textContent='Done! '+ok+' sent'+(skipped?', '+skipped+' skipped':'')+(failed.length?', '+failed.length+' failed':'')+'. Choose the next batch whenever you like.';
  if(failed.length)$('retry').style.display='block';try{lock&&lock.release()}catch{}total();}
$('f').onchange=()=>{const fs=[...$('f').files];$('f').value='';if(fs.length)run(fs)};
$('retry').onclick=()=>run(failed.slice());
</script></body></html>"""


def lan_ips() -> list[str]:
    ips: list[str] = []
    try:  # the address used to reach the network (no packets are sent)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip not in ips and not ip.startswith("127."):
                ips.append(ip)
    except OSError:
        pass
    virtual = ("172.", "192.168.56.", "169.254.")
    ips.sort(key=lambda ip: ip.startswith(virtual))
    return ips or ["127.0.0.1"]


class WifiReceiver:
    def __init__(self, dest: Path, layout: str, convert_heic: bool,
                 on_file: Callable[[str, int], None], port: int = 8080):
        self.dest = Path(dest)
        self.layout = layout
        self.convert = convert_heic
        self.on_file = on_file
        self.port = port
        self.token = secrets.token_hex(3)
        self.server: Optional[ThreadingHTTPServer] = None
        self.received = 0

    @property
    def urls(self) -> list[str]:
        return [f"http://{ip}:{self.port}/?t={self.token}" for ip in lan_ips()]

    def start(self) -> None:
        self.dest.mkdir(parents=True, exist_ok=True)
        self.manifest = Manifest(self.dest)
        self.existing = ExistingIndex(self.dest)
        self.tmpd = tmp_dir(self.dest)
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

    def stop(self) -> None:
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


def _make_handler(rx: WifiReceiver):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):  # keep the console quiet
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _auth(self, q) -> bool:
            if q.get("t", [""])[0] != rx.token:
                self._send(403, "Wrong link. Use the full address shown in iToWin on your PC.", "text/plain")
                return False
            return True

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if not self._auth(q):
                return
            if u.path == "/":
                return self._send(200, PAGE, "text/html; charset=utf-8")
            if u.path == "/stats":
                return self._send(200, json.dumps({"total": len(rx.manifest)}))
            self._send(404, "")

        def do_POST(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            length = int(self.headers.get("Content-Length") or 0)
            if not self._auth(q):
                self._drain(length)
                return
            if u.path == "/check":
                body = self.rfile.read(min(length, 5_000_000))
                try:
                    items = json.loads(body or b"[]")
                except ValueError:
                    items = []
                skip = [i for i, it in enumerate(items)
                        if isinstance(it, list) and len(it) == 2
                        and (f"wifi|{safe_name(it[0])}|{it[1]}" in rx.manifest
                             or rx.existing.has(safe_name(it[0]), int(it[1] or 0)))]
                return self._send(200, json.dumps(skip))
            if u.path == "/upload":
                return self._upload(q, length)
            self._drain(length)
            self._send(404, "")

        def _drain(self, n):
            while n > 0:
                chunk = self.rfile.read(min(n, 1 << 20))
                if not chunk:
                    break
                n -= len(chunk)

        def _upload(self, q, length):
            name = safe_name(q.get("name", [""])[0])
            try:
                size = int(q.get("size", ["0"])[0])
            except ValueError:
                size = -1
            key = f"wifi|{name}|{size}"
            if key in rx.manifest or (size >= 0 and rx.existing.has(name, size)):
                self._drain(length)
                return self._send(200, '{"ok":true,"skipped":true}')
            tmp = rx.tmpd / f"{uuid.uuid4().hex}{Path(name).suffix}"
            got = 0
            try:
                with open(tmp, "wb") as f:
                    remaining = length
                    while remaining > 0:
                        chunk = self.rfile.read(min(remaining, 1 << 20))
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        remaining -= len(chunk)
                if got != length or (size >= 0 and got != size):
                    raise IOError("incomplete upload")
                from datetime import datetime
                lm = q.get("lm", ["0"])[0]
                fallback = datetime.fromtimestamp(int(lm) / 1000) if lm.isdigit() and int(lm) > 0 else None
                place_file(tmp, name, rx.dest, rx.layout, rx.convert, fallback_time=fallback)
                rx.manifest.add(key)
                rx.received += 1
                rx.on_file(name, size)
                self._send(200, '{"ok":true}')
            except Exception as e:
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                self.close_connection = True
                self._send(500, str(e), "text/plain")

    return H
