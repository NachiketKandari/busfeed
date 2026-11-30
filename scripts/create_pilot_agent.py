"""Create the BusFeed pilot agent from the committed spec.

The agent configuration lives in `integrations/bolna/agent/agent.json` and the
system prompt in `integrations/bolna/agent/prompt.md`. Both are committed, so
every agent change is reviewable as a diff. This script only renders the
deployment placeholders from `.env`, calls Bolna's MCP `create_agent`, writes
the new `BOLNA_AGENT_ID` to `.env` and verifies the live agent against the spec.

    python scripts/create_pilot_agent.py
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bolna_agent_config import (
    AgentConfigError,
    diff_agents,
    load_prompt,
    load_spec,
    normalize_live,
    prompt_changed,
    render,
)
from bolna_mcp_client import (
    content_text,
    mcp_session,
    required_env,
    set_env_value,
    structured_result,
)

DEFAULT_AGENT_NAME = "BusFeed - Sahyadri Roadways (Hindi)"


def deployment_env() -> dict[str, str]:
    return {
        "API_PUBLIC_URL": required_env("API_PUBLIC_URL"),
        "AGENT_TOOL_TOKEN": required_env("AGENT_TOOL_TOKEN"),
        "BOLNA_WEBHOOK_TOKEN": required_env("BOLNA_WEBHOOK_TOKEN"),
    }


def prompt_from_live(live: dict[str, Any]) -> str:
    prompts = live.get("agent_prompts")
    if isinstance(prompts, dict):
        task = prompts.get("task_1")
        if isinstance(task, dict) and isinstance(task.get("system_prompt"), str):
            return task["system_prompt"]
    return ""


def describe_drift(
    spec: dict[str, Any], prompt: str, live: dict[str, Any]
) -> list[str]:
    normalized = normalize_live(live, spec, deployment_env())
    problems = [diff.render() for diff in diff_agents(spec, normalized)]
    live_prompt = prompt_from_live(live)
    if live_prompt and prompt_changed(prompt, live_prompt):
        problems.append("~ prompt.md differs from the live system prompt")
    return problems


async def run() -> None:
    spec = load_spec()
    prompt = load_prompt()
    desired = render(spec, deployment_env())
    agent_name = str(spec.get("agent_name") or DEFAULT_AGENT_NAME)

    async with mcp_session() as session:
        result = await session.call_tool(
            "create_agent",
            {
                "agent_config": desired,
                "agent_prompts": {"task_1": {"system_prompt": prompt}},
            },
        )
        text = content_text(result)
        if getattr(result, "is_error", False):
            print(text[:2000])
            raise SystemExit("Bolna rejected the agent configuration.")
        try:
            created = structured_result(result)
        except (ValueError, json.JSONDecodeError):
            created = {}
        agent_id = str(created.get("agent_id") or created.get("id") or "")
        if not agent_id:
            match = re.search(r'"(?:agent_id|id)"\s*:\s*"([^"]+)"', text)
            agent_id = match.group(1) if match else ""
        if not agent_id:
            print(text[:2000])
            raise SystemExit("Could not read the new agent ID from the MCP response.")

        set_env_value("BOLNA_AGENT_ID", agent_id)
        print(f"created: {agent_name}")
        print(f"agent_id_tail={agent_id[-4:]}")

        verification = await session.call_tool("get_agent", {"agent_id": agent_id})
        live = structured_result(verification)
        print("verified_name=" + str(live.get("agent_name") or "unknown"))
        problems = describe_drift(spec, prompt, live)
        for problem in problems:
            print("drift:", problem)
        if not problems:
            print("verified: live agent matches the committed spec")
        print(json.dumps({"created": True}, indent=2))


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except AgentConfigError as exc:
        raise SystemExit(str(exc)) from exc
