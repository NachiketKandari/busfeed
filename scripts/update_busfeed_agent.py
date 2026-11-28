"""Update the existing BusFeed Bolna agent prompt and welcome message through the remote MCP."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

sys.path.insert(0, str(Path(__file__).resolve().parent))
from create_busfeed_agent import PROMPT, WELCOME, required_env  # noqa: E402

MCP_URL = "https://mcp.bolna.ai/api/mcp"


async def run() -> None:
    key = required_env("BOLNA_API_KEY")
    agent_id = required_env("BOLNA_AGENT_ID")
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json, text/event-stream",
        },
        timeout=60.0,
        follow_redirects=True,
    ) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "update_agent",
                    {
                        "agent_id": agent_id,
                        "agent_config": {"agent_welcome_message": WELCOME},
                        "agent_prompts": {"task_1": {"system_prompt": PROMPT}},
                    },
                )
                print(json.dumps(getattr(result, "structured_content", None) or {}, indent=2)[:1000])
                print("updated" if not getattr(result, "is_error", False) else "error")


if __name__ == "__main__":
    asyncio.run(run())
