import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("mcp"), "install .[mcp] to test SDK stdio")
class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_snapshot(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(
            command=sys.executable,
            args=["-B", "-m", "circuit_sprite.mcp_server",
                  str(ROOT / "examples/led"), str(ROOT / "design/led.json")],
            env={"PYTHONPATH": str(ROOT / "src")},
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            self.assertEqual({t.name: set(t.inputSchema["properties"]) for t in tools},
                             {"audit": set(), "component": {"ref"}, "path": {"start", "end"}})
            self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
            audit = await client.call_tool("audit", {})
            self.assertEqual(audit.structuredContent["issues"], [])
            part = await client.call_tool("component", {"ref": "R1"})
            self.assertEqual(len(part.structuredContent["pins"]), 2)
            for end, expected in [("D1.1", True), ("D1.2", False)]:
                result = await client.call_tool("path", {"start": "R1.2", "end": end})
                self.assertIs(result.structuredContent["reachable"], expected)
            bad = await client.call_tool("component", {"ref": "../../README.md"})
            self.assertTrue(bad.isError)
