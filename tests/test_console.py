import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from opslens_mcp.control import Lease
from opslens_mcp.engine import Engine


class Console(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.launch = self.root / "panel.html"
        self.engine = Engine(panel=self.launch, audit=self.root / "audit.jsonl")
        self.engine.start()
        self.addAsyncCleanup(self.engine.close)
        self.panel = self.engine.panel
        self.approval = asyncio.Event()
        publish = self.engine.publish

        def notify():
            publish()
            if self.engine.pending:
                self.approval.set()
            else:
                self.approval.clear()

        self.engine.publish = notify

    async def send(self, action, value=None, *, token=True, origin=None):
        def post():
            headers = {"Origin": origin or self.panel.origin, "Content-Type": "application/json"}
            if token:
                headers["Authorization"] = "Bearer " + self.panel.token
            req = Request(
                self.panel.origin + "/control",
                data=json.dumps(dict(action=action, value=value)).encode(),
                headers=headers,
            )
            try:
                with urlopen(req, timeout=4) as r:
                    return r.status
            except HTTPError as e:
                e.close()
                return e.code

        return await asyncio.to_thread(post)

    async def pending(self):
        await asyncio.wait_for(self.approval.wait(), timeout=3)
        return self.engine.pending[0]

    async def test_auth_and_origin(self):
        self.assertEqual(await self.send("stop", token=False), 403)
        self.assertEqual(await self.send("stop", origin="https://example.invalid"), 403)
        self.assertEqual(await self.send("shell"), 409)
        self.assertEqual(self.engine.state, "ready")

    async def test_pause_then_resume(self):
        self.assertEqual(await self.send("pause"), 200)
        self.assertEqual((await self.engine.call("logs"))["status"], "blocked")
        self.assertEqual(await self.send("resume", 0), 200)
        self.assertEqual((await self.engine.call("network"))["status"], "ok")

    async def test_one_time_approval(self):
        await self.send("policy", "confirm")
        t = asyncio.create_task(self.engine.call("logs"))
        n = await self.pending()
        self.assertEqual(await self.send("approve", n + 1), 409)
        self.assertEqual(await self.send("approve", n), 200)
        self.assertEqual((await t)["status"], "ok")
        b = asyncio.create_task(self.engine.call("logs"))
        m = await self.pending()
        self.assertEqual(await self.send("approve", n), 409)
        await self.send("deny", m)
        self.assertEqual((await b)["reason"], "denied")

    async def test_emergency_cancels_queue_and_running(self):
        self.engine.preview = True
        tasks = [asyncio.create_task(self.engine.call("overview")) for _ in range(3)]
        await asyncio.sleep(0.04)
        self.assertTrue(self.engine.running)
        self.assertEqual(await self.send("stop"), 200)
        results = await asyncio.gather(*tasks)
        self.assertTrue(all(r["status"] == "blocked" for r in results))
        self.assertEqual(await self.send("resume", 1), 409)
        self.assertEqual(await self.send("unlock", 0), 409)
        self.assertEqual(await self.send("unlock", 1), 200)
        self.assertEqual(self.engine.state, "paused")

    async def test_disconnect_cancels_confirmation(self):
        self.engine.confirm = True
        task = asyncio.create_task(self.engine.call("network"))
        n = await self.pending()
        await self.send("disconnect")
        self.assertEqual((await task)["status"], "blocked")
        self.assertEqual(await self.send("approve", n), 409)
        self.assertEqual(self.engine.state, "paused")

    async def test_expensive_scan_requires_approval(self):
        self.engine.mode = "ssh"
        task = asyncio.create_task(self.engine.call("storage"))
        n = await self.pending()
        self.assertEqual(self.engine.entries[0]["reason"], "directory_scan")
        await self.send("deny", n)
        self.assertEqual((await task)["reason"], "denied")

    async def test_single_instance_persistent_latch(self):
        a = Lease(self.root / "state")
        b = Lease(self.root / "state")
        a.acquire()
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        with self.assertRaises(RuntimeError):
            b.acquire()
        a.set_stop(True)
        a.close()
        b.acquire()
        self.assertTrue(b.stopped())
        b.set_stop(False)
        self.assertFalse(b.stopped())

    async def test_only_metadata_on_disk(self):
        await self.engine.call("incident")
        await self.engine.call("config_compare")
        await asyncio.to_thread(self.engine.audit.close)
        self.engine.audit.writer = None
        data = self.engine.audit.path.read_text(encoding="utf8")
        for forbidden in ("3306", "8008", "SERVER_ADDRESS", "/demo/", self.panel.token):
            self.assertNotIn(forbidden, data)
        self.assertEqual(len(self.engine.audit.history("demo", "demo")), 2)
