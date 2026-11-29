"""Shared helpers for the Bolna MCP scripts.

The API key is read from the git-ignored project `.env`. These helpers never
print the key, the agent id or any configured token.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx2
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
MCP_URL = "https://mcp.bolna.ai/api/mcp"


def load_env() -> None:
    load_dotenv(ENV_PATH, override=False)


def required_env(name: str) -> str:
    load_env()
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is missing from .env")
    return value


def set_env_value(key: str, value: str) -> None:
    text = ENV_PATH.read_text(encoding="utf-8")
    pattern = rf"^{re.escape(key)}=.*$"
    if re.search(pattern, text, re.MULTILINE):
        text = re.sub(pattern, f"{key}={value}", text, flags=re.MULTILINE)
    else:
        text = text.rstrip() + f"\n{key}={value}\n"
    ENV_PATH.write_text(text, encoding="utf-8")


def content_text(result: Any) -> str:
    parts: list[str] = []
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        parts.append(json.dumps(structured, ensure_ascii=False))
    for item in result.content:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)
    if getattr(result, "is_error", False) and not parts:
        parts.append("MCP tool returned an error without text content.")
    return "\n".join(parts)


def structured_result(result: Any) -> dict[str, Any]:
    structured = getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        # The MCP server returns the agent object directly. Unwrap the common
        # {"result": ...} envelope if a future version adds one.
        inner = structured.get("result")
        return inner if isinstance(inner, dict) else structured
    data = json.loads(content_text(result))
    if isinstance(data, dict) and isinstance(data.get("result"), dict):
        return data["result"]
    return data


@asynccontextmanager
async def mcp_session() -> AsyncIterator[ClientSession]:
    key = required_env("BOLNA_API_KEY")
    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json, text/event-stream",
        },
        timeout=120.0,
        follow_redirects=True,
    ) as http_client, streamable_http_client(MCP_URL, http_client=http_client) as (
        read,
        write,
    ), ClientSession(read, write) as session:
        await session.initialize()
        yield session
