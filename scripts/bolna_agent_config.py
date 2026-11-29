"""Canonical BusFeed Bolna agent configuration.

`integrations/bolna/agent/agent.json` is the source of truth for everything
except the system prompt, which lives next to it in `prompt.md`. Values that
belong to the deployment rather than the agent are written as `${NAME}`
placeholders and rendered from `.env` only when an agent is created or checked.

The live agent is projected back onto the spec shape before it is written or
compared, so exported files never contain the public host, tool token, webhook
token or Bolna ids.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = ROOT / "integrations" / "bolna" / "agent"
SPEC_PATH = AGENT_DIR / "agent.json"
PROMPT_PATH = AGENT_DIR / "prompt.md"

PLACEHOLDER_RE = re.compile(r"\$\{([A-Z][A-Z0-9_]*)\}")
ORIGIN_RE = re.compile(r"^https?://[^/]+")
KNOWN_PLACEHOLDERS = {
    "API_PUBLIC_URL",
    "AGENT_TOOL_TOKEN",
    "BOLNA_WEBHOOK_TOKEN",
}


class AgentConfigError(RuntimeError):
    """The committed spec or the live agent cannot be reconciled."""


@dataclass(frozen=True)
class ConfigDiff:
    path: str
    desired: Any
    actual: Any

    def render(self) -> str:
        return (
            f"~ {self.path}: {_short(self.actual)} -> {_short(self.desired)}"
        )


def _short(value: Any, limit: int = 120) -> str:
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def load_spec(path: Path = SPEC_PATH) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AgentConfigError(f"Agent spec not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AgentConfigError(f"Agent spec is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AgentConfigError("Agent spec must be a JSON object.")
    return data


def load_prompt(path: Path = PROMPT_PATH) -> str:
    try:
        prompt = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise AgentConfigError(f"Agent prompt not found: {path}") from exc
    prompt = prompt.strip()
    if not prompt:
        raise AgentConfigError("Agent prompt is empty.")
    return prompt


def collect_placeholders(value: Any) -> set[str]:
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, str):
            found.update(PLACEHOLDER_RE.findall(node))

    walk(value)
    return found


def render(value: Any, env: Mapping[str, str]) -> Any:
    """Replace ${NAME} placeholders, failing loudly on a missing value."""
    missing: set[str] = set()

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {key: walk(item) for key, item in node.items()}
        if isinstance(node, list):
            return [walk(item) for item in node]
        if isinstance(node, str):
            def replace(match: re.Match[str]) -> str:
                name = match.group(1)
                resolved = env.get(name, "").strip()
                if not resolved:
                    missing.add(name)
                    return match.group(0)
                return resolved

            rendered = PLACEHOLDER_RE.sub(replace, node)
            leftover = PLACEHOLDER_RE.findall(rendered)
            if leftover:
                missing.update(leftover)
            return rendered
        return node

    rendered = walk(value)
    if missing:
        names = ", ".join(sorted(missing))
        raise AgentConfigError(f"Missing agent configuration values: {names}")
    return rendered


def build_payload(
    spec: dict[str, Any], prompt: str, env: Mapping[str, str]
) -> dict[str, Any]:
    payload = render(spec, env)
    payload["agent_prompts"] = {"task_1": {"system_prompt": prompt}}
    return payload


def _format_path(parts: tuple[str | int, ...]) -> str:
    text = ""
    for part in parts:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += ("." if text else "") + part
    return text


def _match_item(template: Any, live: list[Any], index: int) -> Any:
    if isinstance(template, dict) and template.get("name"):
        name = template["name"]
        named = [item for item in live if isinstance(item, dict) and item.get("name")]
        if named:
            for item in named:
                if item.get("name") == name:
                    return item
            raise AgentConfigError(
                f"Live agent has no list entry named {name!r}; it is not the "
                "agent described by the committed spec."
            )
    if index < len(live):
        return live[index]
    raise AgentConfigError(f"Live agent is missing the list entry at index {index}.")


def _templatize(template: str, live: Any, path: tuple[str | int, ...]) -> Any:
    if live is None:
        return None
    if not isinstance(live, str):
        return live
    if not live:
        return live
    key = str(path[-1]) if path else ""
    if key == "url" or key.endswith("_url"):
        captured = ORIGIN_RE.sub("${API_PUBLIC_URL}", live, count=1)
        if "${API_PUBLIC_URL}" not in captured:
            raise AgentConfigError(
                f"{_format_path(path)} is not an absolute http(s) URL: {live!r}"
            )
        return captured
    # Header values and any other templated scalar are secrets in the live
    # response. Keep the placeholder from the committed spec.
    return template


def normalize_live(
    live: dict[str, Any], spec: dict[str, Any], env: Mapping[str, str]
) -> dict[str, Any]:
    """Project a live agent onto the spec shape with secrets templated back."""

    def capture(template: Any, node: Any, path: tuple[str | int, ...]) -> Any:
        if isinstance(template, dict):
            if not isinstance(node, dict):
                raise AgentConfigError(
                    f"{_format_path(path)} is not an object in the live agent."
                )
            return {
                key: capture(template[key], node.get(key), (*path, key))
                for key in template
            }
        if isinstance(template, list):
            if not isinstance(node, list):
                raise AgentConfigError(
                    f"{_format_path(path)} is not a list in the live agent."
                )
            return [
                capture(item, _match_item(item, node, index), (*path, index))
                for index, item in enumerate(template)
            ]
        if isinstance(template, str) and PLACEHOLDER_RE.search(template):
            return _templatize(template, node, path)
        return node

    return capture(spec, live, ())


def diff_agents(
    desired: Any, actual: Any, path: tuple[str | int, ...] = ()
) -> list[ConfigDiff]:
    diffs: list[ConfigDiff] = []
    if isinstance(desired, dict) and isinstance(actual, dict):
        for key in desired:
            if key not in actual:
                diffs.append(
                    ConfigDiff(_format_path((*path, key)), desired[key], "<missing>")
                )
            else:
                diffs.extend(diff_agents(desired[key], actual[key], (*path, key)))
        for key in actual:
            if key not in desired:
                diffs.append(
                    ConfigDiff(_format_path((*path, key)), "<not in spec>", actual[key])
                )
        return diffs
    if isinstance(desired, list) and isinstance(actual, list):
        if len(desired) != len(actual):
            diffs.append(
                ConfigDiff(
                    _format_path((*path, "length")), len(desired), len(actual)
                )
            )
        for index, (left, right) in enumerate(zip(desired, actual)):
            diffs.extend(diff_agents(left, right, (*path, index)))
        return diffs
    if desired != actual:
        diffs.append(ConfigDiff(_format_path(path), desired, actual))
    return diffs


def prompt_changed(desired: str, live_prompt: str) -> bool:
    return desired.strip() != live_prompt.strip()


def dump_spec(spec: dict[str, Any], path: Path = SPEC_PATH) -> None:
    path.write_text(
        json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def dump_prompt(prompt: str, path: Path = PROMPT_PATH) -> None:
    path.write_text(prompt.strip() + "\n", encoding="utf-8")
