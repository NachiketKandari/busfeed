"""Create the clean-schema BusFeed pilot agent through the Bolna MCP.

Run after .env contains BOLNA_API_KEY, API_PUBLIC_URL, AGENT_TOOL_TOKEN,
BOLNA_WEBHOOK_TOKEN and at least one LIVE_TESTER_NUMBERS entry:

    python scripts/create_pilot_agent.py

The script writes BOLNA_AGENT_ID back to .env. The prompt is versioned in
integrations/bolna/pilot_agent_prompt.md; edit that file, not this script.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

sys.path.insert(0, str(Path(__file__).resolve().parent))
from create_busfeed_agent import (
    MCP_URL,
    ROOT,
    content_text,
    required_env,
    set_env_value,
)
from create_busfeed_agent import (
    agent_config as legacy_agent_config,
)

PROMPT_PATH = ROOT / "integrations" / "bolna" / "pilot_agent_prompt.md"
WELCOME = (
    "Hi, मैं Priya बोल रही हूँ, Sahyadri Roadways से. "
    "आज की journey कैसी रही? 2 minutes बात कर सकते हैं?"
)
AGENT_NAME = "BusFeed — Sahyadri Roadways Pilot"


def pilot_api_tools(public_url: str, tool_token: str) -> dict:
    base = f"{public_url.rstrip('/')}/api/agent/tools/pilot"
    headers = {"X-Agent-Token": tool_token, "Content-Type": "application/json"}

    tools = [
        {
            "key": "custom_task",
            "name": "get_trip_context",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_attempt_id": {
                        "type": "string",
                        "description": "The BusFeed call_attempt_id from user_data",
                    }
                },
                "required": ["call_attempt_id"],
            },
            "description": (
                "Fetch the trip, stop, passenger, language, stop list and "
                "late-night safety flag. Call once at the start."
            ),
            "pre_call_message": "एक second, मैं आपकी journey details check कर लेती हूँ.",
        },
        {
            "key": "custom_task",
            "name": "record_feedback",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_attempt_id": {"type": "string"},
                    "overall_rating": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 5,
                    },
                    "feedback_note": {"type": "string"},
                    "stop_confirmed": {"type": "boolean"},
                    "reported_stop_name": {"type": "string"},
                    "reached_safely": {"type": "boolean"},
                    "safety_detail": {"type": "string"},
                    "callback_requested": {"type": "boolean"},
                    "issue_category": {
                        "type": "string",
                        "enum": [
                            "safety",
                            "punctuality",
                            "cleanliness",
                            "staff",
                            "stop_boarding",
                            "bus_condition",
                            "other",
                        ],
                    },
                    "issue_description": {"type": "string"},
                    "issue_severity": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"],
                    },
                },
                "required": ["call_attempt_id"],
            },
            "description": (
                "Save the overall rating, the passenger's own words, stop "
                "confirmation, callback request and at most one issue."
            ),
            "pre_call_message": "मैं आपका feedback save कर लेती हूँ.",
        },
        {
            "key": "custom_task",
            "name": "flag_stop_mismatch",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_attempt_id": {"type": "string"},
                    "reported_stop_name": {"type": "string"},
                    "still_onboard": {"type": "boolean"},
                    "detail": {"type": "string"},
                },
                "required": ["call_attempt_id", "reported_stop_name"],
            },
            "description": (
                "Flag that the passenger did not get off at the stop the "
                "conductor marked. Say whether they are still on the bus."
            ),
            "pre_call_message": "मैं conductor और ops team को alert कर रही हूँ.",
        },
        {
            "key": "custom_task",
            "name": "flag_safety",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_attempt_id": {"type": "string"},
                    "detail": {"type": "string"},
                    "still_onboard": {"type": "boolean"},
                },
                "required": ["call_attempt_id", "detail"],
            },
            "description": (
                "Escalate a safety or medical concern in the passenger's own "
                "words. Use immediately, before you respond."
            ),
            "pre_call_message": "मैं यह safety alert अभी ops team को भेज रही हूँ.",
        },
    ]

    def param_map(names: list[str]) -> dict:
        return {name: {"$var": name} for name in names}

    params = {
        "get_trip_context": {
            "url": f"{base}/trip-context",
            "param": param_map(["call_attempt_id"]),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "record_feedback": {
            "url": f"{base}/record-feedback",
            "param": param_map(
                [
                    "call_attempt_id",
                    "overall_rating",
                    "feedback_note",
                    "stop_confirmed",
                    "reported_stop_name",
                    "reached_safely",
                    "safety_detail",
                    "callback_requested",
                    "issue_category",
                    "issue_description",
                    "issue_severity",
                ]
            ),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "flag_stop_mismatch": {
            "url": f"{base}/flag-stop-mismatch",
            "param": param_map(
                [
                    "call_attempt_id",
                    "reported_stop_name",
                    "still_onboard",
                    "detail",
                ]
            ),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "flag_safety": {
            "url": f"{base}/flag-safety",
            "param": param_map(["call_attempt_id", "detail", "still_onboard"]),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
    }
    return {"tools": tools, "tools_params": params}


def pilot_agent_config(public_url: str, tool_token: str, webhook_token: str) -> dict:
    config = legacy_agent_config(public_url, tool_token, webhook_token)
    config["agent_name"] = AGENT_NAME
    config["agent_welcome_message"] = WELCOME
    config["webhook_url"] = f"{public_url.rstrip('/')}/api/webhooks/bolna"
    config["webhook_headers"] = {"X-Bolna-Webhook-Token": webhook_token}
    config["tasks"][0]["tools_config"]["api_tools"] = pilot_api_tools(
        public_url, tool_token
    )
    return config


async def run() -> None:
    key = required_env("BOLNA_API_KEY")
    public_url = required_env("API_PUBLIC_URL")
    tool_token = required_env("AGENT_TOOL_TOKEN")
    webhook_token = required_env("BOLNA_WEBHOOK_TOKEN")
    prompt = PROMPT_PATH.read_text(encoding="utf-8").strip()

    async with (
        httpx2.AsyncClient(
            headers={
                "Authorization": f"Bearer {key}",
                "Accept": "application/json, text/event-stream",
            },
            timeout=120.0,
            follow_redirects=True,
        ) as http_client,
        streamable_http_client(MCP_URL, http_client=http_client) as (
            read,
            write,
        ),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        result = await session.call_tool(
            "create_agent",
            {
                "agent_config": pilot_agent_config(
                    public_url, tool_token, webhook_token
                ),
                "agent_prompts": {"task_1": {"system_prompt": prompt}},
            },
        )
        text = content_text(result)
        print(text[:2000])
        match = re.search(r'"agent_id"\s*:\s*"([^"]+)"', text)
        if not match:
            match = re.search(r'"id"\s*:\s*"([^"]+)"', text)
        if not match:
            raise SystemExit("Could not read the new agent ID from the MCP response.")
        agent_id = match.group(1)
        set_env_value("BOLNA_AGENT_ID", agent_id)
        print(f"agent_id_tail={agent_id[-4:]}")
        verification = await session.call_tool("get_agent", {"agent_id": agent_id})
        verify_text = content_text(verification)
        name = re.search(r'"agent_name"\s*:\s*"([^"]+)"', verify_text)
        print("verified_name=" + (name.group(1) if name else "unknown"))
        print(json.dumps({"created": True}, indent=2))


if __name__ == "__main__":
    asyncio.run(run())
