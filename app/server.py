raise SystemExit("broken")
"""Tiny web page that shows which version is live. Standard library only."""
import json
import os
import signal
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = json.loads((Path(__file__).parent / "version.json").read_text())
INFO = {**VERSION, "sha": os.getenv("GIT_SHA", "local")[:7], "pod": socket.gethostname()}

PAGE = """<!doctype html><meta charset="utf-8"><title>Thumbs Up Deploy</title>
<style>
body{margin:0;height:100vh;display:grid;place-content:center;text-align:center;
color:#fff;font-family:system-ui;transition:background .6s}
h1{font-size:22vw;margin:0;line-height:1}p{font-size:3vw;margin:.4em}small{font-size:1.4vw}
</style>
<h1 id="name"></h1><p id="message"></p><small id="meta"></small>
<script>
async function tick(){
  try{
    const v = await (await fetch('/api/version', {cache:'no-store'})).json();
    document.body.style.background = v.colour;
    document.getElementById('name').textContent = v.name;
    document.getElementById('message').textContent = v.message;
    document.getElementById('meta').textContent = 'commit ' + v.sha + '  |  pod ' + v.pod;
  }catch(e){}
}
tick(); setInterval(tick, 700);
</script>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        routes = {
            "/": ("text/html; charset=utf-8", PAGE),
            "/api/version": ("application/json", json.dumps(INFO)),
            "/healthz": ("text/plain", "ok"),
        }
        kind, body = routes.get(self.path, ("text/plain", "not found"))
        data = body.encode()
        self.send_response(200 if self.path in routes else 404)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    # Without this, Python as PID 1 ignores SIGTERM and old pods take 30 s to die.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
