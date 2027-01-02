import sys
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from opslens_mcp.settings import TOOLS


class StdioTest(unittest.IsolatedAsyncioTestCase):
    async def test_protocol_and_tools(self):
        server = StdioServerParameters(
            command=sys.executable, args=["-B", "-m", "opslens_mcp", "serve", "--demo"]
        )
        async with (
            stdio_client(server) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            info = await session.initialize()
            self.assertEqual(info.serverInfo.name, "opslens-mcp")
            listed = await session.list_tools()
            self.assertEqual(set(TOOLS), {t.name for t in listed.tools})
            for t in listed.tools:
                self.assertTrue(t.annotations.readOnlyHint)
                self.assertFalse(t.annotations.destructiveHint)
                result = await session.call_tool(t.name, {})
                self.assertFalse(result.isError, result.content)
                self.assertEqual(result.structuredContent["mode"], "demo")
                self.assertEqual(result.structuredContent["status"], "ok")
            res = await session.call_tool(
                "config_compare", {"include_changes": True, "minutes": 15}
            )
            self.assertIn("deployment", res.structuredContent["checks"])
            for name, kwargs in (
                ("services", {"unit": "bad;cmd"}),
                ("processes", {"pid": -1}),
                ("logs", {"source": "elsewhere"}),
                ("changes", {"minutes": 0}),
            ):
                self.assertTrue((await session.call_tool(name, kwargs)).isError)
