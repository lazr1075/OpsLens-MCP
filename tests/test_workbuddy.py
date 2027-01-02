import asyncio
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from opslens_mcp import __version__
from opslens_mcp.control import Journal
from opslens_mcp.engine import Engine


def http(url, token="", action=None):
    body = json.dumps({"action": action}).encode() if action else None
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    if action:
        headers["Origin"] = url.rsplit("/", 1)[0]
    req = Request(url, data=body, headers=headers)
    try:
        with build_opener(ProxyHandler({})).open(req, timeout=4) as res:
            return res.status, res.read()
    except HTTPError as exc:
        exc.close()
        return exc.code, b""


class Sidebar(unittest.IsolatedAsyncioTestCase):
    async def test_workbuddy_tool(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "console.html"
            cfg = await asyncio.to_thread(
                subprocess.check_output,
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "opslens_mcp",
                    "client-config",
                    "--demo",
                    "--panel",
                    str(file),
                    "--workbuddy",
                    "--panel-port",
                    "0",
                    "--confirm",
                ],
            )
            item = json.loads(cfg)["mcpServers"]["opslens-mcp"]
            params = StdioServerParameters(command=item["command"], args=item["args"])
            async with (
                stdio_client(params) as (reader, writer),
                ClientSession(reader, writer) as session,
            ):
                init = await session.initialize()
                self.assertEqual(init.serverInfo.name, "opslens-mcp")
                self.assertIn("present_files", init.instructions)
                result = await session.call_tool("workbuddy_replay", {})
                self.assertFalse(result.isError)
                self.assertEqual(result.structuredContent["version"], __version__)
                self.assertEqual(result.structuredContent["next_tool"], "present_files")
                (url,) = result.structuredContent["files"]
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                self.assertNotIn(str(file), str(result))
                origin, viewer = url.split("/replay/")
                launcher = await asyncio.to_thread(file.read_text, encoding="utf8")
                operator = launcher.split("/#")[1].split('"')[0]
                self.assertNotIn(operator, str(result))
                status, data = await asyncio.to_thread(http, url)
                self.assertEqual(status, 200)
                self.assertIn("历史回放", data.decode())
                self.assertNotIn(operator.encode(), data)
                self.assertNotIn(b"__SCRIPT__", data)
                self.assertNotIn(b"__STYLE__", data)
                _, data = await asyncio.to_thread(http, origin + "/state", viewer)
                self.assertEqual(json.loads(data)["count"], 0)
                self.assertNotIn(operator.encode(), data)
                for action in ("stop", "approve", "unlock", "pause", "resume", "policy", "example"):
                    code, _ = await asyncio.to_thread(http, origin + "/control", viewer, action)
                    self.assertEqual(code, 403)
                self.assertEqual(
                    (await asyncio.to_thread(http, origin + "/operator", viewer))[0], 403
                )
                self.assertEqual(
                    (await asyncio.to_thread(http, origin + "/operator", operator))[0], 204
                )
                self.assertEqual(
                    (await asyncio.to_thread(http, origin + "/state", "invalid"))[0], 403
                )

    async def test_separate_panel_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "private.html"
            first = Engine(panel=file, workbuddy=True)
            first.start()
            old = first.panel.viewer
            await first.close()
            second = Engine(panel=file, workbuddy=True)
            second.start()
            try:
                self.assertNotEqual(old, second.panel.viewer)
                self.assertEqual(
                    (await asyncio.to_thread(http, second.panel.origin + "/state", old))[0], 403
                )
            finally:
                await second.close()

    def test_legacy_history(self):
        row = {
            "tool": "network",
            "probes": {
                "listeners": {"state": "truncated", "ms": 5, "argv": "secret"},
                "other": {"ms": -1, "state": "ok"},
                "unexpected": "bad",
            },
            "commands": {"sensitive": "secret"},
        }
        kept = Journal.history_row(row)
        self.assertEqual(kept["probes"], {"listeners": {"state": "truncated", "ms": 5}})
        self.assertNotIn("secret", str(kept))

    def test_requires_launcher(self):
        with self.assertRaises(ValueError):
            Engine(workbuddy=True)
