import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from social_info.guide import GETTING_STARTED


async def check_server():
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "social_info", "serve"],
        cwd=str(Path(__file__).parents[1]),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            initialized = await client.initialize()
            assert "social_getting_started" in initialized.instructions
            assert "立即下单" in initialized.instructions
            tools = await client.list_tools()
            names = {tool.name for tool in tools.tools}
            assert {"social_getting_started", "social_search", "social_view", "social_interact", "social_media"} <= names
            guide = await client.call_tool("social_getting_started", {})
            assert "confirm=false" in guide.structuredContent["guide"]
            assert "NOTICE_BLOCKING" in guide.structuredContent["guide"]
            result = await client.call_tool("social_session_status", {})
            assert result.structuredContent["ok"] is True
            assert result.structuredContent["browser"] == "stopped"
            extension = await client.call_tool("social_extension_status", {})
            assert isinstance(extension.structuredContent["connected"], bool)
            assert extension.structuredContent["port"] == 8766


def test_mcp_stdio():
    asyncio.run(check_server())


def test_agent_guide_matches_installed_document():
    document = Path(__file__).parents[1] / "docs" / "AGENT_GUIDE.md"
    assert document.read_text(encoding="utf-8") == GETTING_STARTED
