"""Loopback-only operator console. Browser I/O never runs in the SSH loop."""

import asyncio
import concurrent.futures
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__

DEFAULT_PORTS = {"workbuddy": 37463, "codex": 37464, "deepseek": 37465}
# Stable file signatures allow existing launchers and replay keys to be reused.
PREFIX = "<!doctype html><!-- Linux Diagnostics session -->"


class LocalServer(ThreadingHTTPServer):
    request_queue_size = 16
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        # Browsers close streams on navigation. Never log auth headers or URLs.
        pass


def resume_key(path):
    # This secret never leaves the server. An unrelated file must never be used or replaced.
    keyfile = path.with_suffix(path.suffix + ".replay.key")
    if keyfile.is_symlink():
        raise ValueError("Refusing a symlink for the replay key")
    if not keyfile.exists():
        with open(keyfile, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
            f.write(b"linux-diag-v1 " + secrets.token_hex(32).encode())
    if not keyfile.is_file():
        raise ValueError("Expected a private replay key file")
    with keyfile.open("rb") as f:
        raw = f.read(128)
    if not re.fullmatch(rb"linux-diag-v1 [0-9a-f]{64}", raw):
        raise ValueError("Invalid replay key. Check the .html.replay.key next to --panel")
    return raw


class Panel:
    def __init__(self, engine, path):
        self.engine = engine
        self.path = path
        self.loop = asyncio.get_running_loop()
        self.signal = threading.Condition()
        self.serial = 0
        self.snapshot = {}
        self.closed = False
        self.token = secrets.token_urlsafe(32)
        self.viewer = secrets.token_urlsafe(32) if engine.replay else None
        self.instance = secrets.token_hex(12)
        assets = Path(__file__).parent
        self.page = (
            (assets / "console.html")
            .read_text(encoding="utf-8")
            .replace("/*__STYLE__*/", (assets / "console.css").read_text(encoding="utf-8"))
            .replace("/*__SCRIPT__*/", (assets / "console.js").read_text(encoding="utf-8"))
        )
        self.server = LocalServer(("127.0.0.1", engine.panel_port), Handler)
        self.server.panel = self
        self.host = "127.0.0.1:" + str(self.server.server_port)
        self.origin = "http://" + self.host
        self.url = self.origin + "/#" + self.token
        try:
            if path:
                if path.suffix.lower() != ".html" or path.is_symlink():
                    raise ValueError("Choose a dedicated .html path for the console")
                if path.exists():
                    with path.open("rb") as f:
                        if f.read(len(PREFIX)) != PREFIX.encode():
                            raise ValueError("Refusing to overwrite an unrelated HTML file")
                if self.viewer:
                    scope = [
                        engine.client,
                        self.host,
                        str(path.resolve()),
                        engine.profile,
                        engine.alias,
                        engine.target,
                        str(engine.audit.path),
                    ]
                    self.secret = hmac.digest(
                        resume_key(path), json.dumps(scope).encode(), "sha256"
                    )
                    self.scope = hashlib.sha256(self.secret).hexdigest()[:24]
                self.launcher = (
                    PREFIX
                    + f'<meta charset="utf-8"><meta name="referrer" content="no-referrer"><meta http-equiv="refresh" content="0;url={self.url}"><a href="{self.url}">打开安全控制台</a>'
                )
                self.replace(self.launcher)
        except Exception:
            self.server.server_close()
            raise
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.1,), daemon=True)
        self.thread.start()

    @property
    def replay_url(self):
        if not self.viewer:
            raise RuntimeError("WorkBuddy view disabled")
        return self.origin + "/replay/" + self.viewer

    def ticket(self, expires):
        return expires + "." + hmac.digest(self.secret, expires.encode(), "sha256").hex()

    def session(self, auth):
        """Only the viewer can pair a tab. A ticket can never authorize /control or /state."""
        if not self.viewer or not auth.isascii():
            return None
        if re.fullmatch(r"Resume [0-9]{10}\.[a-f0-9]{64}", auth):
            ticket = auth[7:]
            expires = ticket.split(".")[0]
            if int(expires) <= time.time() or not secrets.compare_digest(
                ticket, self.ticket(expires)
            ):
                return None
        elif not secrets.compare_digest(auth, "Bearer " + self.viewer):
            return None
        ticket = self.ticket(str(int(time.time()) + 86400))
        return dict(viewer=self.viewer, ticket=ticket, instance=self.instance, scope=self.scope)

    def replace(self, html):
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
            f.write(html.encode("utf-8"))
        try:
            os.replace(f.name, self.path)
        finally:
            Path(f.name).unlink(missing_ok=True)

    def publish(self, snapshot):
        # Freeze the small, mutable part. No disk writes, socket sends or JSON encoding here.
        snapshot["instance"] = self.instance
        snapshot["version"] = __version__
        snapshot["rows"] = [row.copy() for row in snapshot["rows"]]
        with self.signal:
            self.serial += 1
            self.snapshot = snapshot
            self.signal.notify_all()

    def close(self):
        with self.signal:
            self.closed = True
            self.signal.notify_all()
        self.server.shutdown()
        self.server.server_close()
        if self.path:
            try:
                if self.path.read_text(encoding="utf-8") == self.launcher:
                    self.replace(
                        PREFIX
                        + '<meta charset="utf-8"><p>会话已关闭。请在客户端启动 MCP 后重新打开本文件。</p>'
                    )
            except (OSError, UnicodeError):
                pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(8)
        self.panel = self.server.panel

    def send(self, code=200, body=b"", mime="text/plain", nonce=None):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if nonce:
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; style-src 'nonce-{nonce}'; script-src 'nonce-{nonce}'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
        self.end_headers()
        self.wfile.write(body)

    def authorized(self, *, viewer=False):
        auth = self.headers.get("Authorization", "")
        return (
            self.headers.get("Host") == self.panel.host
            and auth.isascii()
            and (
                secrets.compare_digest(auth, "Bearer " + self.panel.token)
                or (
                    viewer
                    and self.panel.viewer is not None
                    and secrets.compare_digest(auth, "Bearer " + self.panel.viewer)
                )
            )
            and self.headers.get("Origin", self.panel.origin) == self.panel.origin
        )

    def do_GET(self):
        p = self.panel
        if (
            self.headers.get("Host") != p.host
            or self.headers.get("Origin", p.origin) != p.origin
            or (
                self.headers.get("Sec-Fetch-Site") == "cross-site"
                and self.path == "/replay/session"
            )
        ):
            return self.send(403)
        if self.path == "/replay/session" and p.viewer:
            session = p.session(self.headers.get("Authorization", ""))
            if not session:
                return self.send(403)
            return self.send(200, json.dumps(session).encode(), "application/json")
        if self.path == "/" or (
            p.viewer and re.fullmatch(r"/replay(?:/[-A-Za-z0-9_]{43})?/?", self.path)
        ):
            nonce = secrets.token_urlsafe(18)
            page = p.page.replace("__NONCE__", nonce).replace("__SCOPE__", getattr(p, "scope", ""))
            return self.send(200, page.encode(), "text/html", nonce)
        if self.path == "/operator":
            return self.send(204 if self.authorized() else 403)
        if not self.authorized(viewer=True):
            return self.send(403)
        if self.path == "/state":
            return self.send(200, json.dumps(p.snapshot).encode(), "application/json")
        if self.path != "/events":
            return self.send(404)
        self.send(mime="text/event-stream")
        last = -1
        while True:
            with p.signal:
                p.signal.wait_for(lambda last=last: p.closed or p.serial != last, timeout=4)
                if p.closed:
                    return
                changed = last != p.serial
                last = p.serial
                snapshot = p.snapshot
            line = (
                "data: " + json.dumps(snapshot, ensure_ascii=True, separators=(",", ":"))
                if changed
                else ": keepalive"
            )
            self.wfile.write((line + "\n\n").encode())
            self.wfile.flush()

    def do_POST(self):
        if (
            self.path != "/control"
            or not self.authorized()
            or self.headers.get("Origin") != self.panel.origin
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 512:
                return self.send(400)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("action"), str):
                return self.send(400)
            value = data.get("value")
            if type(value) not in (str, int, type(None)):
                return self.send(400)
            future = asyncio.run_coroutine_threadsafe(
                self.panel.engine.control(data["action"], value), self.panel.loop
            )
            accepted = future.result(timeout=3)
        except (ValueError, RecursionError):
            return self.send(400)
        except (OSError, RuntimeError, concurrent.futures.CancelledError):
            return self.send(503)
        self.send(200 if accepted else 409)
