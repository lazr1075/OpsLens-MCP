import asyncio
import http.client
import json
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from opslens_mcp import __version__
from opslens_mcp.engine import Engine
from opslens_mcp.panel import DEFAULT_PORTS


def get(panel, path, authorization="", **headers):
    conn = http.client.HTTPConnection(panel.host, timeout=3)
    try:
        conn.request("GET", path, headers={"Authorization": authorization, **headers})
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


class Pairing(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.launcher = Path(self.tmp.name) / "private.html"
        self.engine = Engine(panel=self.launcher, workbuddy=True)
        self.engine.start()
        self.addAsyncCleanup(self.close_active)

    async def close_active(self):
        await self.engine.close()

    async def request(self, *args, **kwargs):
        return await asyncio.to_thread(get, self.engine.panel, *args, **kwargs)

    async def paired(self):
        status, body = await self.request("/replay/session", "Bearer " + self.engine.panel.viewer)
        self.assertEqual(status, 200)
        session = json.loads(body)
        self.assertNotIn(self.engine.panel.token, str(session))
        return session["ticket"]

    async def test_shell_has_no_authority(self):
        p = self.engine.panel
        self.assertEqual(DEFAULT_PORTS["workbuddy"], 37463)
        for path in ("/replay", "/replay/", "/replay/" + p.viewer):
            status, body = await self.request(path)
            self.assertEqual(status, 200)
            self.assertNotIn(p.viewer.encode(), body)
            self.assertNotIn(p.token.encode(), body)
            self.assertNotIn(p.secret, body)
        for route in ("/events", "/state", "/operator", "/replay/session", "/replayX"):
            self.assertEqual((await self.request(route))[0], 403)
        for headers in (
            {"Origin": "https://example.invalid"},
            {"Host": "elsewhere"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            self.assertEqual(
                (await self.request("/replay/session", "Bearer " + p.viewer, **headers))[0], 403
            )

    async def test_same_port_restart_and_scope(self):
        p = self.engine.panel
        ticket = await self.paired()
        port = p.server.server_port
        await self.engine.close()
        self.engine = Engine(panel=self.launcher, workbuddy=True, panel_port=port)
        self.engine.start()
        q = self.engine.panel
        self.assertEqual(p.origin, q.origin)
        self.assertNotEqual(p.instance, q.instance)
        self.assertNotEqual(p.token, q.token)
        status, data = await self.request("/replay/session", "Resume " + ticket)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)["viewer"], q.viewer)
        for auth in ("Bearer " + p.viewer, "Bearer " + p.token, "Resume " + ticket):
            for route in ("/operator", "/state"):
                self.assertEqual((await self.request(route, auth))[0], 403)
        for invalid in (q.ticket(str(int(time.time()) - 10)), ticket[:-1] + "x", ticket + "0"):
            self.assertEqual((await self.request("/replay/session", "Resume " + invalid))[0], 403)
        for difference in ("target", "client", "alias", "profile"):
            await self.engine.close()
            self.engine = Engine(panel=self.launcher, workbuddy=True, panel_port=port)
            setattr(self.engine, difference, "different")
            self.engine.start()
            self.assertEqual((await self.request("/replay/session", "Resume " + ticket))[0], 403)

    async def test_only_one_listener(self):
        second = Engine(
            panel=self.launcher, workbuddy=True, panel_port=self.engine.panel.server.server_port
        )
        with self.assertRaises(OSError):
            second.start()
        self.assertIn(self.engine.panel.token, self.launcher.read_text(encoding="utf-8"))
        await second.close()

    async def test_key_revocation(self):
        first = await self.paired()
        port = self.engine.panel.server.server_port
        await self.engine.close()
        key = self.launcher.with_suffix(".html.replay.key")
        key.unlink()
        self.engine = Engine(panel=self.launcher, workbuddy=True, panel_port=port)
        self.engine.start()
        self.assertEqual((await self.request("/replay/session", "Resume " + first))[0], 403)


class Clients(unittest.IsolatedAsyncioTestCase):
    async def test_native_config(self):
        for client in ("codex", "deepseek"):
            with self.subTest(client=client), tempfile.TemporaryDirectory() as d:
                cfg = await asyncio.to_thread(
                    subprocess.check_output,
                    [
                        sys.executable,
                        "-I",
                        "-X",
                        "utf8",
                        "-m",
                        "opslens_mcp",
                        "client-config",
                        "--demo",
                        "--client",
                        client,
                        "--panel",
                        str(Path(d) / "本机 demo.html"),
                        "--panel-port",
                        "0",
                    ],
                )
                if client == "codex":
                    entry = tomllib.loads(cfg.decode())["mcp_servers"]["opslens-mcp"]
                else:
                    self.assertIn(b"@deepseek-ai/dsh-mcp-manager/server", cfg)
                    entry = json.loads(cfg.split(b"config: ", 1)[1])
                    self.assertEqual(entry["serverName"], "opslens-mcp")
                    self.assertEqual(entry["transport"], "stdio")
                self.assertEqual(entry["args"][0], "-I")
                params = StdioServerParameters(command=entry["command"], args=entry["args"])
                async with stdio_client(params) as streams, ClientSession(*streams) as session:
                    init = await session.initialize()
                    self.assertEqual(init.serverInfo.name, "opslens-mcp")
                    self.assertNotIn("present_files", init.instructions)
                    names = [tool.name for tool in (await session.list_tools()).tools]
                    self.assertNotIn("workbuddy_replay", names)
                    self.assertEqual(len(names), 12)
                    await session.call_tool("incident", {})
                    data = (await session.call_tool("diagnostic_replay", {})).structuredContent
                    self.assertEqual(data["version"], __version__)
                    self.assertEqual(data["recent"][0]["tool"], "incident")
                    self.assertIn("/replay/", data["url"])
                    self.assertNotIn("commands", str(data))
                    self.assertNotIn("ticket", str(data))

    def test_invalid_options(self):
        for args in (
            ["--workbuddy"],
            ["--panel-port", "1"],
            ["--panel", "x.html", "--panel-port", "65536"],
            ["--client", "deepseek", "--workbuddy", "--panel", "x.html"],
        ):
            result = subprocess.run(
                [sys.executable, "-I", "-m", "opslens_mcp", "client-config", "--demo", *args],
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
