"""Real loopback handshake and channels, fixture responses. No shell is started."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path

import asyncssh

from opslens_mcp.collector import plan
from opslens_mcp.control import Lease
from opslens_mcp.engine import Engine
from opslens_mcp.transport import COMMAND, SOURCE


class Loopback(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        client = asyncssh.generate_private_key("ssh-ed25519")
        host = asyncssh.generate_private_key("ssh-ed25519")
        client.write_private_key(root / "client")
        self.connections = 0
        self.requests = []
        outer = self

        class Server(asyncssh.SSHServer):
            def connection_made(self, conn):
                outer.connections += 1

            def public_key_auth_supported(self):
                return True

            def validate_public_key(self, username, key):
                return username == "diag" and key == client.convert_to_public()

        self.reply = None
        self.channels = 0

        async def handler(proc):
            self.channels += 1
            if (await proc.stdin.readexactly(len(SOURCE.decode()))) != SOURCE.decode():
                proc.exit(1)
                return
            proc.stdout.write("READY\n")
            while data := await proc.stdin.readline():
                req = json.loads(data)
                self.requests.append((proc.command, req))
                reply = self.reply or json.dumps(
                    dict(
                        status="ok", checks={label: {"state": "ok", "ms": 1} for label in plan(req)}
                    )
                )
                proc.stdout.write(reply + "\n")
            proc.exit(0)

        self.listener = await asyncssh.create_server(
            Server, "127.0.0.1", 0, server_host_keys=[host], process_factory=handler
        )
        port = self.listener.get_port()
        self.known = root / "known_hosts"
        self.known.write_bytes(f"[127.0.0.1]:{port} ".encode() + host.export_public_key())
        node = root / "node.toml"
        node.write_text(
            f'[ssh]\nhost="127.0.0.1"\nport={port}\nusername="diag"\nclient_key="client"\nknown_hosts="known_hosts"\n',
            encoding="utf-8",
        )
        self.engine = Engine(node)
        # The loopback fixture must never acquire the operator's live SSH lease.
        self.engine.lease = Lease(root / "fixture-state")
        self.node = node

    async def asyncTearDown(self):
        await self.engine.close()
        self.listener.close()
        await self.listener.wait_closed()

    async def test_reuse_one_worker_per_session(self):
        results = await asyncio.gather(self.engine.call("overview"), self.engine.call("network"))
        self.assertEqual([r["status"] for r in results], ["ok", "ok"], results)
        self.assertEqual(self.connections, 1)
        self.assertEqual(len(self.requests), 2)
        for command, data in self.requests:
            self.assertEqual(command, COMMAND)
            self.assertIn(data["tool"], ("overview", "network"))
        self.assertEqual(self.channels, 1)
        self.assertEqual([r["worker_reused"] for r in results], [False, True])
        await self.engine.backend.close()
        self.assertEqual((await self.engine.call("changes"))["status"], "ok")
        self.assertEqual(self.connections, 2)

    async def test_untrusted_key_stops_before_exec(self):
        self.known.write_text("")
        result = await self.engine.call("overview")
        self.assertEqual(result["reason"], "host_key_or_public_key_rejected")
        self.assertEqual(self.requests, [])

    async def test_generated_config_to_ssh(self):
        import sys

        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        p = await asyncio.create_subprocess_exec(
            sys.executable,
            "-B",
            "-m",
            "opslens_mcp",
            "client-config",
            "--config",
            str(self.node),
            stdout=asyncio.subprocess.PIPE,
        )
        output, _ = await p.communicate()
        self.assertEqual(p.returncode, 0)
        entry = json.loads(output)["mcpServers"]["opslens-mcp"]
        # Give the stdio subprocess its own temporary directory and real OS lock.
        temp_env = {key: str(self.node.parent) for key in ("TMPDIR", "TEMP", "TMP")}
        async with (
            stdio_client(StdioServerParameters(**entry, env=temp_env)) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            for name in ("overview", "network"):
                response = await session.call_tool(name, {})
                self.assertFalse(response.isError)
                self.assertEqual(response.structuredContent["mode"], "ssh")
                self.assertEqual(response.structuredContent["status"], "ok")
        self.assertEqual((len(self.requests), self.connections), (2, 1))

    async def test_invalid_reply_no_raw_error(self):
        self.reply = "sensitive garbage"
        result = await self.engine.call("overview")
        self.assertEqual(result["status"], "error")
        self.assertNotIn("sensitive", json.dumps(result))
        self.reply = None
        self.assertEqual((await self.engine.call("overview"))["status"], "ok")
        self.assertEqual(self.channels, 2)

    async def test_worker_refresh(self):
        await self.engine.call("overview")
        self.engine.backend.last_used -= 100
        result = await self.engine.call("network")
        self.assertFalse(result["worker_reused"])
        self.assertEqual((self.channels, self.connections), (2, 1))

    async def test_invalid_metadata(self):
        self.reply = json.dumps(
            {"status": "ok", "checks": {"memory": {"state": "secret", "ms": 1}}}
        )
        result = await self.engine.call("overview")
        self.assertEqual(result["status"], "error")
        self.assertNotIn("secret", json.dumps(result))
