from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

from app.domain.enums import IssueCategory, IssueSeverity

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from bolna_agent_config import (
    AgentConfigError,
    build_payload,
    collect_placeholders,
    diff_agents,
    load_prompt,
    load_spec,
    normalize_live,
    prompt_changed,
    render,
)

ENV = {
    "API_PUBLIC_URL": "https://busfeed-pilot.example.com",
    "AGENT_TOOL_TOKEN": "test-tool-token-value",
    "BOLNA_WEBHOOK_TOKEN": "test-webhook-token-value",
}

TOOL_PATHS = {
    "get_trip_context": "/api/agent/tools/pilot/trip-context",
    "record_feedback": "/api/agent/tools/pilot/record-feedback",
    "flag_stop_mismatch": "/api/agent/tools/pilot/flag-stop-mismatch",
    "flag_safety": "/api/agent/tools/pilot/flag-safety",
}


def _walk_strings(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for item in value.values():
            found.extend(_walk_strings(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(_walk_strings(item))
    elif isinstance(value, str):
        found.append(value)
    return found


def test_spec_is_valid_json_and_uses_only_known_placeholders() -> None:
    spec = load_spec()
    assert spec["agent_type"] == "simple_llm_agent"
    assert spec["agent_name"] == "BusFeed - Sahyadri Roadways (Hindi)"
    assert collect_placeholders(spec) == {
        "API_PUBLIC_URL",
        "AGENT_TOOL_TOKEN",
        "BOLNA_WEBHOOK_TOKEN",
    }
    assert not [value for value in _walk_strings(spec) if value.startswith("http")]


def test_spec_tools_match_the_pilot_api_routes() -> None:
    spec = load_spec()
    tools = spec["tasks"][0]["tools_config"]["api_tools"]
    names = [tool["name"] for tool in tools["tools"]]
    assert names == [
        "get_trip_context",
        "record_feedback",
        "flag_stop_mismatch",
        "flag_safety",
    ]
    for name, path in TOOL_PATHS.items():
        assert tools["tools_params"][name]["url"] == f"${{API_PUBLIC_URL}}{path}"
        assert tools["tools_params"][name]["headers"]["X-Agent-Token"] == (
            "${AGENT_TOOL_TOKEN}"
        )
    assert spec["webhook_url"] == "${API_PUBLIC_URL}/api/webhooks/bolna"
    assert spec["webhook_headers"] == {
        "X-Bolna-Webhook-Token": "${BOLNA_WEBHOOK_TOKEN}"
    }


def test_spec_issue_enums_match_the_domain() -> None:
    spec = load_spec()
    properties = spec["tasks"][0]["tools_config"]["api_tools"]["tools"][1][
        "parameters"
    ]["properties"]
    assert set(properties["issue_category"]["enum"]) == {
        item.value for item in IssueCategory
    }
    assert set(properties["issue_severity"]["enum"]) == {
        item.value for item in IssueSeverity
    }


def test_prompt_mentions_every_configured_tool() -> None:
    prompt = load_prompt()
    for name in TOOL_PATHS:
        assert name in prompt


def test_render_replaces_every_placeholder() -> None:
    payload = render(load_spec(), ENV)
    dumped = json.dumps(payload, ensure_ascii=False)
    assert "${" not in dumped
    assert ENV["AGENT_TOOL_TOKEN"] in dumped
    assert (
        f"{ENV['API_PUBLIC_URL']}/api/agent/tools/pilot/trip-context" in dumped
    )


def test_render_fails_when_a_value_is_missing() -> None:
    with pytest.raises(AgentConfigError, match="AGENT_TOOL_TOKEN"):
        render(load_spec(), {**ENV, "AGENT_TOOL_TOKEN": ""})


def test_build_payload_attaches_the_prompt() -> None:
    prompt = load_prompt()
    payload = build_payload(load_spec(), prompt, ENV)
    assert payload["agent_prompts"]["task_1"]["system_prompt"] == prompt
    assert payload["webhook_url"].endswith("/api/webhooks/bolna")


def test_live_agent_round_trips_to_the_committed_spec() -> None:
    spec = load_spec()
    live = render(spec, ENV)
    live["id"] = "agent_secret_id"
    live["agent_status"] = "processed"
    live["created_at"] = "2026-11-29T00:00:00"
    live["webhook_headers"]["X-Bolna-Webhook-Token"] = ENV["BOLNA_WEBHOOK_TOKEN"]

    normalized = normalize_live(live, spec, ENV)

    assert normalized == spec
    dumped = json.dumps(normalized, ensure_ascii=False)
    for secret in (
        ENV["AGENT_TOOL_TOKEN"],
        ENV["BOLNA_WEBHOOK_TOKEN"],
        ENV["API_PUBLIC_URL"],
        "agent_secret_id",
    ):
        assert secret not in dumped


def test_export_keeps_null_when_a_templated_header_is_missing() -> None:
    spec = load_spec()
    live = render(spec, ENV)
    del live["webhook_headers"]["X-Bolna-Webhook-Token"]

    normalized = normalize_live(live, spec, ENV)

    assert normalized["webhook_headers"]["X-Bolna-Webhook-Token"] is None


def test_diff_reports_the_changed_path() -> None:
    spec = load_spec()
    live = render(spec, ENV)
    live["tasks"][0]["tools_config"]["transcriber"]["model"] = "nova-2"

    diffs = diff_agents(spec, normalize_live(live, spec, ENV))

    assert [diff.path for diff in diffs] == [
        "tasks[0].tools_config.transcriber.model"
    ]
    assert "saaras:v4" in diffs[0].render()
    assert "nova-2" in diffs[0].render()


def test_prompt_change_is_detected_but_whitespace_is_ignored() -> None:
    prompt = load_prompt()
    assert not prompt_changed(prompt, prompt + "\n\n")
    assert prompt_changed(prompt, prompt.replace("90 seconds", "2 minutes"))
