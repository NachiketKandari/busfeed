"""Compare, capture and apply the committed Bolna agent configuration.

    python scripts/sync_bolna_agent.py check    # repo vs live; exit 1 on drift
    python scripts/sync_bolna_agent.py export  # live -> repo snapshot
    python scripts/sync_bolna_agent.py apply   # repo -> live (supported fields)

`check` never prints secrets: it reports only that a value differs from `.env`.
`export` refuses to overwrite the committed spec when the live agent has a
different name, unless `--force` is passed, so the legacy agent cannot be
captured into the pilot files by accident.

The MCP `update_agent` tool can change the name, welcome message, webhook URL,
synthesizer settings and system prompt. Tool definitions, transcriber settings
and LLM settings are create-time fields; change them in the spec and create a
new agent, or edit them in Bolna and run `export`.
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bolna_agent_config import (
    AgentConfigError,
    diff_agents,
    dump_prompt,
    dump_spec,
    load_prompt,
    load_spec,
    normalize_live,
    prompt_changed,
    render,
)
from bolna_mcp_client import (
    mcp_session,
    required_env,
    structured_result,
)

SUPPORTED_PREFIXES = (
    "agent_name",
    "agent_welcome_message",
    "webhook_url",
    "tasks[0].tools_config.synthesizer.",
)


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


async def fetch_live(agent_id: str) -> dict[str, Any]:
    async with mcp_session() as session:
        result = await session.call_tool("get_agent", {"agent_id": agent_id})
        if getattr(result, "is_error", False):
            raise SystemExit("Bolna could not return the configured agent.")
        return structured_result(result)


def _path_text(parts: tuple[str | int, ...]) -> str:
    text = ""
    for part in parts:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += ("." if text else "") + str(part)
    return text


def describe_deployment(
    live: dict[str, Any], spec: dict[str, Any], env: dict[str, str]
) -> list[str]:
    """Report secret/host drift without printing any secret value."""
    problems: list[str] = []

    def walk(template: Any, node: Any, path: tuple[str | int, ...]) -> None:
        if isinstance(template, dict):
            source = node if isinstance(node, dict) else {}
            for key in template:
                walk(template[key], source.get(key), (*path, key))
            return
        if isinstance(template, list):
            items = node if isinstance(node, list) else []
            for index, item in enumerate(template):
                match = None
                if isinstance(item, dict) and item.get("name"):
                    match = next(
                        (
                            candidate
                            for candidate in items
                            if isinstance(candidate, dict)
                            and candidate.get("name") == item["name"]
                        ),
                        None,
                    )
                elif index < len(items):
                    match = items[index]
                walk(item, match, (*path, index))
            return
        if not isinstance(template, str):
            return
        for name in sorted(set(re.findall(r"\$\{([A-Z][A-Z0-9_]*)\}", template))):
            if node == "**********":
                continue
            if name == "API_PUBLIC_URL":
                expected = env["API_PUBLIC_URL"].rstrip("/")
                if not isinstance(node, str) or not node.startswith(expected + "/"):
                    problems.append(
                        f"{_path_text(path)}: host differs from API_PUBLIC_URL"
                    )
            else:
                expected = env[name]
                if not isinstance(node, str) or node != expected:
                    problems.append(f"{_path_text(path)}: differs from {name} in .env")

    walk(spec, live, ())
    return problems


def current_drift(
    live: dict[str, Any], spec: dict[str, Any], prompt: str, env: dict[str, str]
) -> tuple[list[str], bool]:
    normalized = normalize_live(live, spec, env)
    problems = [diff.render() for diff in diff_agents(spec, normalized)]
    live_prompt = prompt_from_live(live)
    changed = bool(live_prompt) and prompt_changed(prompt, live_prompt)
    if changed:
        problems.append("~ prompt.md: system prompt differs")
    problems.extend(f"~ {item}" for item in describe_deployment(live, spec, env))
    return problems, changed


def command_check(
    live: dict[str, Any], spec: dict[str, Any], prompt: str, env: dict[str, str]
) -> int:
    problems, _ = current_drift(live, spec, prompt, env)
    if problems:
        print(f"drift: {len(problems)} difference(s) between the repo and the live agent")
        for problem in problems:
            print(problem)
        return 1
    print("in sync: the live agent matches the committed spec")
    return 0


def command_export(
    live: dict[str, Any], spec: dict[str, Any], env: dict[str, str], force: bool
) -> int:
    live_name = str(live.get("agent_name") or "")
    spec_name = str(spec.get("agent_name") or "")
    if live_name != spec_name and not force:
        print(f"refusing to export: live agent is {live_name!r}, spec is {spec_name!r}")
        print("run with --force only if this is the agent you mean to capture")
        return 2
    normalized = normalize_live(live, spec, env)
    dump_spec(normalized)
    live_prompt = prompt_from_live(live)
    if live_prompt:
        dump_prompt(live_prompt)
    else:
        print("warning: live agent returned no system prompt; prompt.md was kept")
    print(f"exported: {spec_name}")
    print("wrote: integrations/bolna/agent/agent.json")
    print("wrote: integrations/bolna/agent/prompt.md")
    return 0


def _supported(path: str) -> bool:
    return any(
        path == prefix or path.startswith(prefix) for prefix in SUPPORTED_PREFIXES
    )


def command_apply(
    live: dict[str, Any], spec: dict[str, Any], prompt: str, env: dict[str, str]
) -> int:
    desired = render(spec, env)
    normalized = normalize_live(live, spec, env)
    diffs = diff_agents(spec, normalized)
    live_prompt = prompt_from_live(live)
    prompt_diff = not live_prompt or prompt_changed(prompt, live_prompt)

    deployment = describe_deployment(live, spec, env)
    url_mismatch = any(item.startswith("webhook_url:") for item in deployment)
    other_mismatch = [
        item for item in deployment if not item.startswith("webhook_url:")
    ]

    if not diffs and not prompt_diff and not url_mismatch:
        if other_mismatch:
            print("cannot rotate header tokens through the MCP update_agent tool:")
            for item in other_mismatch:
                print(f"  {item}")
            print("rotate in Bolna, then recreate the agent from the spec")
            return 2
        print("in sync: nothing to apply")
        return 0

    if other_mismatch:
        print("warning: these header values still differ from .env:")
        for item in other_mismatch:
            print(f"  {item}")
        print("rotate them in Bolna after this update; MCP update_agent cannot set headers")

    unsupported = [diff for diff in diffs if not _supported(diff.path)]
    if unsupported:
        print("cannot apply through the MCP update_agent tool:")
        for diff in unsupported:
            print(diff.render())
        print("recreate the agent from the spec, or edit it in Bolna and run export")
        return 2

    config: dict[str, Any] = {}
    by_path = {diff.path: diff for diff in diffs}
    if "agent_name" in by_path:
        config["agent_name"] = desired["agent_name"]
    if "agent_welcome_message" in by_path:
        config["agent_welcome_message"] = desired["agent_welcome_message"]
    if "webhook_url" in by_path or url_mismatch:
        config["webhook_url"] = desired["webhook_url"]
    if any(
        diff.path.startswith("tasks[0].tools_config.synthesizer.") for diff in diffs
    ):
        synthesizer = desired["tasks"][0]["tools_config"]["synthesizer"]
        config["synthesizer"] = {
            "provider": synthesizer["provider"],
            "provider_config": synthesizer["provider_config"],
        }

    arguments: dict[str, Any] = {"agent_id": required_env("BOLNA_AGENT_ID")}
    if config:
        arguments["agent_config"] = config
    if prompt_diff:
        arguments["agent_prompts"] = {"task_1": {"system_prompt": prompt}}

    async def call() -> None:
        async with mcp_session() as session:
            result = await session.call_tool("update_agent", arguments)
            if getattr(result, "is_error", False):
                raise SystemExit("Bolna rejected the update.")

    asyncio.run(call())
    print("applied: run `check` to confirm the live agent")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "export", "apply"))
    parser.add_argument(
        "--force", action="store_true", help="export even when names differ"
    )
    args = parser.parse_args()

    spec = load_spec()
    prompt = load_prompt()
    env = deployment_env()
    agent_id = required_env("BOLNA_AGENT_ID")
    live = asyncio.run(fetch_live(agent_id))

    if args.command == "check":
        return command_check(live, spec, prompt, env)
    if args.command == "export":
        return command_export(live, spec, env, args.force)
    return command_apply(live, spec, prompt, env)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AgentConfigError as exc:
        raise SystemExit(str(exc)) from exc
