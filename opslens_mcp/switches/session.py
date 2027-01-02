"""Single serialized SSH shell. The engine owns consent and the single-host lease."""

import asyncio
import os
import re
import time

from ..transport import SSH
from . import SAMPLED, request
from .parse import analyse, parse

ANSI = re.compile(rb"\x1b\[[0-9;?]*[a-zA-Z]")
PAGER = re.compile(
    rb"(?:-{2,}\s*More\s*-{2,}|---- More ----)(?:\s*\([^()\r\n]{1,80}\))?[\x08 \t]*$", re.I
)


class SwitchSSH(SSH):
    def __init__(self, ssh, device):
        self.vendor = device["vendor"]
        self.device = dict(vendor=self.vendor, ports=tuple(device["ports"]))
        self.password = ssh.get("auth") == "password"
        opts = ssh.copy()
        opts.pop("auth", None)
        opts.setdefault("client_key", None)
        super().__init__(opts)
        if self.password:
            self.options.update(client_keys=None, preferred_auth="password", password_auth=True)
        self.prompt = None

    async def read(self, login=False):
        buf = bytearray()
        pages = 0
        while True:
            chunk = await self.worker.stdout.read(8192)
            if not chunk:
                raise EOFError
            buf.extend(chunk)
            if len(buf) > 196608:
                raise ValueError("response limit")
            last = ANSI.sub(b"", bytes(buf[-512:])).replace(b"\r", b"").split(b"\n")[-1].strip()
            if login:
                pattern = (
                    rb"<[a-zA-Z0-9_.:/-]{1,80}>"
                    if self.vendor in ("huawei", "h3c")
                    else rb"[a-zA-Z0-9_.:/-]{1,80}[>#]"
                )
                if re.fullmatch(pattern, last):
                    self.prompt = last
                    return
            elif last == self.prompt:
                return (
                    ANSI.sub(b"", bytes(buf))
                    .decode("utf-8", "replace")
                    .replace("\r", "")
                    .rsplit("\n", 1)[0]
                )
            elif PAGER.fullmatch(last):
                if pages >= 32:
                    raise ValueError("page limit")
                pages += 1
                del buf[buf.rfind(b"\n") + 1 :]
                self.worker.stdin.write(b" ")
                await self.worker.stdin.drain()

    async def run(self, q):
        import asyncssh

        # Rebuild the approved batch locally before opening any channel.
        expected = request(
            self.device,
            q["tool"],
            port=q["port"],
            sample_seconds=q["interval"] if q["tool"] in SAMPLED else None,
        )
        if q != expected:
            raise ValueError("Switch plan mismatch")
        q = expected
        async with self.lock:
            try:
                async with asyncio.timeout(45):
                    if not self.conn or self.conn.is_closed():
                        self.discard()
                        opts = self.options.copy()
                        if self.password:
                            if not os.getenv("OPSLENS_SSH_PASSWORD"):
                                return dict(status="error", reason="password_unavailable")
                            opts["password"] = os.environ["OPSLENS_SSH_PASSWORD"]
                        self.conn = await asyncssh.connect(**opts)
                    reused = (
                        self.worker is not None
                        and not self.worker.stdout.at_eof()
                        and time.monotonic() - self.last_used < 90
                    )
                    if not reused:
                        self.discard()
                        self.worker = await self.conn.create_process(
                            term_type="vt100",
                            term_size=(160, 80),
                            encoding=None,
                            stderr=asyncssh.STDOUT,
                        )
                        await asyncio.wait_for(self.read(True), 6)
                    checks = {}
                    times = {}
                    for k, cmd in q["commands"].items():
                        if k == "repeat":
                            await asyncio.sleep(q["interval"])
                        t = time.monotonic()
                        self.worker.stdin.write(cmd.encode("ascii") + b"\n")
                        await self.worker.stdin.drain()
                        body = await asyncio.wait_for(self.read(), 8)
                        times[k] = time.monotonic()
                        checks[k] = await asyncio.to_thread(
                            parse,
                            k,
                            body.removeprefix(cmd).strip(),
                            q["port"],
                            round(1000 * (times[k] - t)),
                        )
                    self.last_used = time.monotonic()
                    result = analyse(q, checks, times)
                    result["session_reused"] = reused
                    return result
            except BaseException:
                self.abort()
                raise
