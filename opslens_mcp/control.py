"""Process exclusion, persistent stop latch and nonblocking audit output."""

import hashlib
import json
import os
import queue
import tempfile
import threading
from collections import deque
from pathlib import Path


class SessionBusy(RuntimeError):
    """Another MCP process is holding the single-host lease."""


class Lease:
    """OS releases the advisory lock on exit. A separate stop flag survives exit."""

    def __init__(self, root=None):
        # Share the lock and persistent stop flag with earlier releases.
        self.root = root or Path(tempfile.gettempdir()) / (
            "linux-diag-" + hashlib.sha256(os.fsencode(Path.home())).hexdigest()[:16]
        )
        self.flag = self.root / "stopped"
        self.file = None

    def acquire(self):
        if self.file:
            return
        self.root.mkdir(mode=0o700, exist_ok=True)
        if self.root.is_symlink() or (
            os.name != "nt"
            and (self.root.stat().st_uid != os.getuid() or self.root.stat().st_mode & 0o077)
        ):
            raise PermissionError("Private state directory required")
        file = (self.root / "active.lock").open("a+b")
        try:
            file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            file.close()
            raise SessionBusy("Another Linux diagnostics session is active") from exc
        self.file = file

    def close(self):
        if self.file:
            self.file.close()
            self.file = None

    def stopped(self):
        try:
            self.flag.stat()
        except FileNotFoundError:
            return False
        return True

    def set_stop(self, locked):
        if locked:
            self.flag.touch(mode=0o600)
        else:
            self.flag.unlink(missing_ok=True)


class Journal:
    """Keep slow filesystems off the diagnostic path. Only accept metadata."""

    def __init__(self, path):
        self.path = path
        self.items = queue.Queue(maxsize=256)
        self.warning = None
        self.writer = None

    def append(self, row):
        if not self.path:
            return
        if self.writer is None:
            self.writer = threading.Thread(target=self.write, daemon=True)
            self.writer.start()
        try:
            self.items.put_nowait(row)
        except queue.Full:
            self.warning = "queue_full"

    def write(self):
        while True:
            row = self.items.get()
            if row is None:
                return
            try:
                if self.path.exists() and self.path.stat().st_size >= 2 * 1024 * 1024:
                    self.path.replace(self.path.with_suffix(".jsonl.1"))
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=True) + "\n")
            except OSError:
                self.warning = "write_failed"

    def close(self):
        if self.writer:
            try:
                self.items.put(None, timeout=0.5)
                self.writer.join(timeout=2)
            except queue.Full:
                self.warning = "queue_full"

    @staticmethod
    def history_row(row):
        # Previous releases also saved probe timings. Project only those fields.
        item = {
            k: str(row.get(k, ""))[:64] for k in ("utc", "tool", "status", "elapsed_ms", "reason")
        }
        probes = row.get("probes")
        item["probes"] = {}
        if isinstance(probes, dict):
            for label, value in probes.items():
                if len(item["probes"]) >= 32:
                    break
                if (
                    isinstance(value, dict)
                    and len(label) <= 48
                    and isinstance(value.get("state"), str)
                    and type(value.get("ms")) is int
                    and 0 <= value["ms"] < 10**9
                ):
                    item["probes"][label] = dict(state=value["state"][:32], ms=value["ms"])
        return item

    def history(self, node, mode, device="linux"):
        rows = deque(maxlen=80)
        if not self.path:
            return []
        for file in [self.path.with_suffix(".jsonl.1"), self.path]:
            try:
                with file.open("rb") as f:
                    f.seek(max(0, os.fstat(f.fileno()).st_size - 131072))
                    for line in f:
                        try:
                            row = json.loads(line)
                            if (
                                isinstance(row, dict)
                                and row.get("node") == node
                                and row.get("mode") == mode
                                and row.get("device", "linux") == device
                            ):
                                rows.append(self.history_row(row))
                        except (ValueError, RecursionError):
                            continue
            except OSError:
                continue
        return list(reversed(rows))
