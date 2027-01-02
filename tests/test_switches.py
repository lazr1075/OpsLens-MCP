import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import asyncssh
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from opslens_mcp.control import Lease, SessionBusy
from opslens_mcp.engine import Engine
from opslens_mcp.switches import TOOLS, VENDORS, example, profile, request
from opslens_mcp.switches.demo import demo, sample
from opslens_mcp.switches.parse import analyse, parse


class Profiles(unittest.TestCase):
    def test_matrix(self):
        for v in VENDORS:
            for t in TOOLS:
                with self.subTest(vendor=v, tool=t):
                    q = request(example(v), t)
                    for cmd in q["commands"].values():
                        self.assertRegex(cmd, r"^(?:show|display) [A-Za-z0-9/ -]+$")
                    result = demo(q)
                    self.assertEqual(result["status"], "ok")
                    if t == "incident":
                        e = result["evidence"]
                        self.assertEqual(e["delta"]["increments"]["crc"], 58)
                        self.assertIn("rx_low", e["findings"])
                        self.assertEqual(len(e["ports"]), 24)
                        self.assertEqual([x["kind"] for x in e["events"]], ["down", "up"])
                        self.assertEqual(sum(x.get("selected", False) for x in e["ports"]), 1)

    def test_scope(self):
        for p in [
            "foo",
            "GE1/0/2\n",
            "Gi1/2;show version",
            "Gi1/0/1 | include",
            "Gi1/2\t",
            "GE1/0/3\rquit",
        ]:
            with self.assertRaises(ValueError):
                profile("h3c", [p])
        for kwargs in [
            dict(port="GE1/0/7"),
            dict(sample_seconds=0),
            dict(sample_seconds=11),
            dict(sample_seconds=True),
        ]:
            with self.assertRaises(ValueError):
                request(example("h3c"), "traffic", **kwargs)
        with self.assertRaises(ValueError):
            request(profile("cisco", []), "incident")
        with self.assertRaises(ValueError):
            request(example("ruijie"), "containers")

    def test_port_columns_and_invalid_metrics(self):
        rows = parse(
            "ports", "Gi1/1 connected 100 a-full a-1000\nGi1/2 notconnect 10 auto auto", None
        )["data"]["ports"]
        self.assertEqual(rows[0]["speed"], "1000")
        self.assertNotIn("speed", rows[1])
        for raw in ["Mem: 10 200", "Total: 1 Used: " + "9" * 400]:
            self.assertEqual(parse("ram", raw, None)["state"], "unparsed")
        for v in VENDORS:
            result = demo(request(example(v), "traffic"))
            self.assertEqual(result["evidence"]["delta"]["rx_pct"], 0.8)

    def test_projection(self):
        p = "GigabitEthernet 1/0/8"
        self.assertEqual(parse("detail", "GE1/0/9 is up\n24 CRC", p)["state"], "unparsed")
        self.assertEqual(parse("detail", "% Invalid input detected", p)["state"], "unsupported")
        self.assertEqual(parse("detail", "no metrics", p)["state"], "unparsed")
        self.assertEqual(parse("detail", "1" * 4096, p)["state"], "truncated")
        dom = parse("dom", "Current RX Power(dBm): -28.7", p)
        self.assertEqual(dom["data"]["rx_alarm"], "unknown")
        self.assertNotIn(
            "secret", json.dumps(parse("buffer", "10:00:00 Gi1/0/8 down password=secret", p))
        )
        self.assertNotIn("events", parse("buffer", "Gi1/0/7 down", p).get("data", {}))
        first = parse("detail", "GE1/0/8 is up\n72 CRC", p)
        second = parse("detail", "GE1/0/8 is up\n0 CRC", p)
        times = {"detail": 0, "repeat": 2}
        for reading, state in [(first, "measured"), (second, "reset_or_wrap")]:
            ev = analyse(
                request(example("h3c"), "traffic"), {"detail": first, "repeat": reading}, times
            )["evidence"]
            self.assertEqual(ev["delta"]["state"], state)
            self.assertFalse(ev["findings"])
        self.assertEqual(
            analyse(request(example("h3c"), "incident"), {"detail": first}, times)["status"],
            "insufficient",
        )


class Devices(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.key = asyncssh.generate_private_key("ssh-ed25519")
        self.key.write_private_key(self.root / "client")
        host = asyncssh.generate_private_key("ssh-ed25519")
        outer = self
        self.requests = []
        self.sessions = 0
        self.v = "h3c"
        self.password = False
        self.stall = asyncio.Event()
        self.hold = False

        class Server(asyncssh.SSHServer):
            def public_key_auth_supported(self):
                return not outer.password

            def validate_public_key(self, user, key):
                return key == outer.key.convert_to_public()

            def password_auth_supported(self):
                return outer.password

            def validate_password(self, user, password):
                return password == "fixture-pass"

        async def shell(proc):
            self.sessions += 1
            if proc.command:
                proc.exit(2)
                return
            prompt = "<access01>" if self.v in ("h3c", "huawei") else "access01#"
            proc.stdout.write("Authorized\n" + prompt)
            q = request(example(self.v), "incident")
            try:
                while command := await proc.stdin.readline():
                    command = command.strip()
                    self.requests.append(command)
                    key = next((k for k, c in q["commands"].items() if c == command), None)
                    if not key:
                        proc.exit(2)
                        return
                    if self.hold:
                        self.stall.set()
                        await proc.stdin.read()
                        return
                    if key == "detail" and self.requests.count(command) % 2 == 0:
                        key = "repeat"
                    body = sample(self.v, key)
                    if key == "ports":
                        part, body = body.split("\n", 1)
                        proc.stdout.write(part + "\n\x1b[7m--More--\x1b[0m")
                        if await proc.stdin.read(1) != " ":
                            return
                    proc.stdout.write(body + "\n" + prompt)
            except (OSError, asyncssh.Error):
                pass
            finally:
                proc.exit(0)

        self.listener = await asyncssh.create_server(
            Server,
            "127.0.0.1",
            0,
            server_host_keys=[host],
            process_factory=shell,
            line_editor=False,
        )
        self.port = self.listener.get_port()
        self.known = self.root / "known"
        self.known.write_bytes(f"[127.0.0.1]:{self.port} ".encode() + host.export_public_key())
        self.node = self.root / "switch.toml"
        self.engines = []

    async def asyncTearDown(self):
        for eng in self.engines:
            if eng.state != "closed":
                await eng.close()
        self.listener.close()
        await self.listener.wait_closed()

    def engine(self, confirm=False):
        auth = 'auth="password"' if self.password else 'client_key="client"'
        self.node.write_text(
            f'[device]\ntype="switch"\nvendor="{self.v}"\nports={json.dumps(example(self.v)["ports"])}\n[ssh]\nhost="127.0.0.1"\nusername="ops"\nport={self.port}\nknown_hosts="known"\n{auth}\n'
        )
        eng = Engine(
            self.node, confirm=confirm, panel=self.root / "panel.html" if confirm else None
        )
        eng.lease = Lease(self.root / "mutex")
        self.engines.append(eng)
        return eng

    async def test_revalidate_before_connection(self):
        self.v = "h3c"
        engine = self.engine()
        q = request(example(self.v), "overview")
        q["commands"]["ports"] = "show version"
        with self.assertRaises(ValueError):
            await engine.backend.run(q)
        self.assertEqual(self.sessions, 0)

    async def test_shell(self):
        for v in VENDORS:
            with self.subTest(v=v):
                self.v = v
                self.requests.clear()
                eng = self.engine()
                before = self.sessions
                result = await eng.call("incident", sample_seconds=1)
                self.assertEqual(result["status"], "ok", result)
                self.assertEqual(result["evidence"]["delta"]["increments"]["crc"], 58)
                self.assertGreaterEqual(result["evidence"]["delta"]["seconds"], 1)
                self.assertEqual(len(result["evidence"]["ports"]), 24)
                self.assertEqual(
                    self.requests, list(request(example(v), "incident")["commands"].values())
                )
                self.assertTrue((await eng.call("optical"))["session_reused"])
                self.assertEqual(self.sessions, before + 1)
                await eng.close()

    async def test_confirm_and_stop(self):
        eng = self.engine(True)

        async def submit():
            task = asyncio.create_task(eng.call("optical"))
            for _i in range(100):
                if eng.pending:
                    break
                await asyncio.sleep(0.01)
            self.assertIsNotNone(eng.pending)
            return task

        first = await submit()
        self.assertEqual(self.sessions, 0)
        self.assertEqual(
            eng.entries[0]["commands"],
            {"dom": "display transceiver diagnosis interface GigabitEthernet 1/0/8"},
        )
        await eng.control("deny", eng.pending[0])
        self.assertEqual((await first)["status"], "blocked")
        self.assertFalse(self.requests)
        with self.assertRaises(SessionBusy):
            Lease(self.root / "mutex").acquire()
        self.hold = True
        second = await submit()
        await eng.control("approve", eng.pending[0])
        await asyncio.wait_for(self.stall.wait(), 4)
        await eng.control("stop")
        self.assertEqual((await second)["reason"], "cancelled")
        self.assertIsNone(eng.backend.conn)
        self.assertTrue(eng.lease.stopped())

    async def test_bad_host(self):
        self.known.write_bytes(b"")
        self.assertEqual((await self.engine().call("optical"))["status"], "error")
        self.assertFalse(self.requests)

    async def test_password(self):
        self.password = True
        with patch.dict("os.environ", {"OPSLENS_SSH_PASSWORD": "fixture-pass"}):
            res = await self.engine().call("optical")
            self.assertNotIn("fixture-pass", json.dumps(res))
            self.assertEqual(res["status"], "ok", res)

    async def test_handoff(self):
        path = self.root / "link.opscase"
        linux = Engine(case=path)
        result = await linux.call("network")
        await linux.close()
        self.assertTrue(result["case"]["saved"])
        self.assertNotIn("192.0.2", path.read_text())
        switch = Engine(case=path, switch="h3c")
        res = await switch.call("incident")
        await switch.close()
        self.assertEqual(res["case"]["previous"]["links"][0]["rx_errors"], 24)
        self.assertEqual(res["case"]["relationship"], "unverified")
        res = await self._real_case(path)
        self.assertEqual(res["case"], {"error": "case_unavailable"})

    async def _real_case(self, path):
        eng = self.engine()
        eng.case = path
        return await eng.call("optical")


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_clients(self):
        for client in ("workbuddy", "codex", "deepseek"):
            with tempfile.TemporaryDirectory() as tmp:
                params = StdioServerParameters(
                    command=sys.executable,
                    args=[
                        "-I",
                        "-m",
                        "opslens_mcp",
                        "serve",
                        "--demo",
                        "--switch",
                        "h3c",
                        "--client",
                        client,
                        "--panel",
                        str(Path(tmp) / "panel.html"),
                        "--panel-port",
                        "0",
                    ],
                )
                async with stdio_client(params) as streams, ClientSession(*streams) as session:
                    await session.initialize()
                    tools = (await session.list_tools()).tools
                    self.assertEqual(
                        {t.name for t in tools},
                        set(TOOLS)
                        | {"workbuddy_replay" if client == "workbuddy" else "diagnostic_replay"},
                    )
                    self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
                    self.assertTrue(
                        (await session.call_tool("incident", {"port": "Gi1/0/9"})).isError
                    )
                    for t in TOOLS:
                        res = await session.call_tool(t, {})
                        self.assertFalse(res.isError, res.content)
                        self.assertEqual(res.structuredContent["status"], "ok")
