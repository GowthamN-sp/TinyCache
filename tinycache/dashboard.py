"""Local HTTP adapter. All database operations stay on the asyncio thread."""

import asyncio
import json
import shlex
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

WEB = Path(__file__).with_name("web")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/style.css": ("style.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


class Dashboard:
    def __init__(self, host, port, loop, server, monitor):
        self.loop = loop
        self.server = server
        self.monitor = monitor
        self.http = ThreadingHTTPServer((host, port), Handler)
        self.http.dashboard = self
        self.worker = Thread(target=self.http.serve_forever, daemon=True)

    def start(self):
        self.worker.start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()
        self.worker.join()

    async def dispatch(self, command):
        if command is None:
            return self.monitor.state()
        return self.server.process(command)

    def request(self, command=None):
        future = asyncio.run_coroutine_threadsafe(self.dispatch(command), self.loop)
        return future.result(timeout=5)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Avoid writing a log line on every dashboard refresh.
        pass

    def allowed(self):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        return self.headers.get("Origin", f"http://{host}") == f"http://{host}"

    def reply(self, body, mime="application/json", status=200):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self.reply((WEB / name).read_bytes(), mime)
        if self.path == "/api/state":
            return self.reply(self.server.dashboard.request())
        self.send_error(404)

    def do_POST(self):
        if not self.allowed() or self.headers.get("X-TinyCache") != "console":
            return self.send_error(403)
        if self.path != "/api/command":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError("Enter a command of at most 8192 bytes")
            parts = shlex.split(self.rfile.read(size).decode())
            if parts and parts[0].upper() == "FLUSHDB":
                raise ValueError("Use the terminal CLI to clear the whole database")
        except ValueError as error:
            return self.reply({"error": str(error)}, status=400)

        self.reply(self.server.dashboard.request(json.dumps(parts).encode()))
