"""Small Bolna MCP client used to verify the voice integration.

Usage:
    python scripts/bolna_mcp.py tools
    python scripts/bolna_mcp.py agents
    python scripts/bolna_mcp.py tool <name> '<json-args>'

The API key is loaded from the git-ignored project .env file.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
MCP_URL = "https://mcp.bolna.ai/api/mcp"


def api_key() -> str:
    key = os.getenv("BOLNA_API_KEY", "").strip()
    if not key:
        raise SystemExit("BOLNA_API_KEY is not set in the git-ignored .env file.")
    return key


def content_text(result) -> str:  # type: ignore[no-untyped-def]
    parts = []
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        parts.append(json.dumps(structured, indent=2))
    for item in result.content:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)
    if getattr(result, "is_error", False) and not parts:
        parts.append("MCP tool returned an error without text content.")
    return "\n".join(parts)


async def run() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "tools"
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {api_key()}",
            "Accept": "application/json, text/event-stream",
        },
        timeout=60.0,
        follow_redirects=True,
    ) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                if command == "tools":
                    result = await session.list_tools()
                    for tool in result.tools:
                        print(f"{tool.name}\t{(tool.description or '').splitlines()[0][:120]}")
                    return
                if command == "agents":
                    result = await session.call_tool("list_agents", {})
                    print(content_text(result))
                    return
                if command == "schema":
                    result = await session.list_tools()
                    tool = next(item for item in result.tools if item.name == sys.argv[2])
                    print(json.dumps(tool.input_schema, indent=2))
                    return
                if command == "tool":
                    name = sys.argv[2]
                    arguments = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
                    result = await session.call_tool(name, arguments)
                    print(content_text(result))
                    return
                if command == "tool-file":
                    name = sys.argv[2]
                    arguments = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
                    result = await session.call_tool(name, arguments)
                    print(content_text(result))
                    return
                if command == "get-agent":
                    result = await session.call_tool("get_agent", {"agent_id": sys.argv[2]})
                    print(content_text(result))
                    return
                if command == "dump-agent":
                    result = await session.call_tool("get_agent", {"agent_id": sys.argv[2]})
                    structured = getattr(result, "structured_content", None)
                    data = structured if structured is not None else json.loads(content_text(result))
                    Path(sys.argv[3]).write_text(
                        json.dumps(data, indent=2, ensure_ascii=False),
                        encoding="utf-8",
                    )
                    print(sys.argv[3])
                    return
                raise SystemExit(f"Unknown command: {command}")


if __name__ == "__main__":
    asyncio.run(run())
