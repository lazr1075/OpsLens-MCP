"""One SSH connection and one reusable process per configured node."""

import asyncio
import hashlib
import json
import shlex
import time
from pathlib import Path

from .collector import plan

WORKER = Path(__file__).with_name("collector.py").read_text(encoding="utf-8")
# Keep the SSH command short even on servers with small exec request limits.
# The loader reads only the pinned package bytes. Request data follows the handshake.
SOURCE = WORKER.encode("utf-8")
LOADER = (
    "import hashlib,sys\n"
    f"source=sys.stdin.buffer.read({len(SOURCE)})\n"
    f"if hashlib.sha256(source).hexdigest()!={hashlib.sha256(SOURCE).hexdigest()!r}:sys.exit(1)\n"
    "program=compile(source,'collector.py','exec')\n"
    "print('READY')\n"
    "exec(program)\n"
)
COMMAND = "/usr/bin/python3 -I -S -u -c " + shlex.quote(LOADER)
MAX_REPLY = 262144
STATES = {
    "ok",
    "truncated",
    "failed",
    "missing",
    "denied",
    "unreadable",
    "timeout",
    "not_running",
    "wrong_service",
    "changed_during_collection",
}


def payload(q):
    return (json.dumps(q, ensure_ascii=True) + "\n").encode("ascii")


def decode(raw, q):
    result = json.loads(raw)
    if not isinstance(result, dict) or result.get("status") not in (
        "ok",
        "partial",
        "insufficient",
        "not_configured",
    ):
        raise ValueError("invalid status")
    checks = result.get("checks")
    if not isinstance(checks, dict) or checks.keys() != plan(q).keys():
        raise ValueError("unexpected probes")
    for entry in checks.values():
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("state"), str)
            or entry["state"] not in STATES
            or type(entry.get("ms")) is not int
            or entry["ms"] < 0
        ):
            raise ValueError("invalid probe metadata")
    return result


class SSH:
    def __init__(self, ssh):
        self.options = {k: v for k, v in ssh.items() if k not in ("alias", "client_key")}
        self.options.update(
            client_keys=[ssh["client_key"]],
            config=None,
            agent_path=None,
            preferred_auth="publickey",
            password_auth=False,
            kbdint_auth=False,
            keepalive_interval=20,
            connect_timeout=8,
            login_timeout=8,
        )
        self.conn = None
        self.lock = asyncio.Lock()

        self.worker = None
        self.last_used = 0.0

    def discard(self):
        if self.worker:
            self.worker.close()
            self.worker = None

    def abort(self):
        """Cut the current transport without waiting on a remote reply."""
        self.discard()
        if self.conn:
            self.conn.abort()
            self.conn = None

    async def close(self):
        self.discard()
        if self.conn:
            self.conn.close()
            await self.conn.wait_closed()
            self.conn = None

    async def run(self, q):
        import asyncssh

        async with self.lock:
            try:
                async with asyncio.timeout(30):
                    if self.conn is None or self.conn.is_closed():
                        self.discard()
                        self.conn = await asyncssh.connect(**self.options)
                    if self.worker and (
                        self.worker.stdout.at_eof() or time.monotonic() - self.last_used >= 90
                    ):
                        self.discard()
                    reused = self.worker is not None
                    if not reused:
                        self.worker = await self.conn.create_process(
                            COMMAND, encoding=None, stderr=asyncssh.DEVNULL
                        )
                        self.worker.stdin.write(SOURCE)
                        await self.worker.stdin.drain()
                        if await self.worker.stdout.readexactly(6) != b"READY\n":
                            raise RuntimeError("worker startup failed")
                    self.worker.stdin.write(payload(dict(q, watch_channel=True)))
                    await self.worker.stdin.drain()
                    raw = bytearray()
                    while not raw.endswith(b"\n"):
                        chunk = await self.worker.stdout.read(8192)
                        if not chunk:
                            raise RuntimeError("worker stopped")
                        raw.extend(chunk)
                        if len(raw) > MAX_REPLY:
                            raise ValueError("oversized response")
                    result = decode(raw, q)
                    result["worker_reused"] = reused
                    self.last_used = time.monotonic()
                    return result
            except BaseException:
                # A cancelled, oversized or malformed frame must never become the next answer.
                self.discard()
                raise
