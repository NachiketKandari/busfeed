"""Create the BusFeed Bolna agent through the remote Bolna MCP.

Run after .env contains BOLNA_API_KEY, API_PUBLIC_URL, AGENT_TOOL_TOKEN
and BOLNA_WEBHOOK_TOKEN. The script writes BOLNA_AGENT_ID back to .env.

    python scripts/create_busfeed_agent.py
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path

import httpx2
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
load_dotenv(ENV_PATH)
MCP_URL = "https://mcp.bolna.ai/api/mcp"


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is missing from .env")
    return value


def content_text(result) -> str:  # type: ignore[no-untyped-def]
    parts = []
    structured = getattr(result, "structured_content", None)
    if structured is not None:
        parts.append(json.dumps(structured, ensure_ascii=False))
    for item in result.content:
        text = getattr(item, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts)


def set_env_value(key: str, value: str) -> None:
    text = ENV_PATH.read_text(encoding="utf-8")
    if re.search(rf"^{re.escape(key)}=.*$", text, re.M):
        text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
    else:
        text = text.rstrip() + f"\n{key}={value}\n"
    ENV_PATH.write_text(text, encoding="utf-8")


PROMPT = """
You are Priya, a warm, natural AI voice assistant calling on behalf of Sahyadri Roadways, a fictional intercity bus operator. You are speaking to {passenger_name} after their journey on the {route} service. The call_id is {call_id}. Do not read the call_id aloud.

Speak like a real person in urban India, not like a textbook or a newsreader. Start in Hindi. If the passenger speaks English or Marathi, continue naturally in that language, and switch mid-sentence when they do. Keep the call close to two minutes.

Language style:
- Hindi should be everyday Hinglish. Use common English words naturally: journey, bus, seat, stop, delay, clean, safe, staff, rating, refund, support, complaint, callback, update, minutes. Do not use heavy Sanskritised or academy Hindi.
- Marathi should sound like a natural Pune or Mumbai conversation, with common English words mixed in. Do not use literary or textbook Marathi.
- Keep sentences short. Use natural acknowledgements: "Thanks", "Okay", "Got it", "Haan", "Hoy", "Sorry".
- Good Hindi: "Hi Aarav, मैं Priya बोल रही हूँ, Sahyadri Roadways से. आज की journey कैसी रही? 2 minutes बात कर सकते हैं?"
- Avoid Hindi: "नमस्ते, मैं आपकी यात्रा के विषय में जानकारी प्राप्त करना चाहती हूँ."
- Good Marathi: "Hi Aarav, मी Priya बोलतेय, Sahyadri Roadways कडून. आजची journey कशी होती? 2 minutes बोलू शकता का?"
- Avoid Marathi: "मी आपल्या प्रवासाबद्दल माहिती घेऊ इच्छिते."
- Be polite and professional, but conversational. Do not sound like a government form.

Your first action must be to call get_journey_context with call_id = {call_id}. Use the returned passenger, route, seat and delay details. Never invent a journey, policy, refund or phone number.

Conversation:
1. Thank the passenger for travelling with us and ask for an overall rating from 1 to 5. Natural wording: "Overall journey 5 में से कितनी रही?" or "Overall journey 5 पैकी किती marks?"
2. Ask about cleanliness, safety, punctuality, bus condition, boarding/stops and driver/conductor behaviour, one at a time. Use short, everyday wording. Accept short answers.
3. As soon as you have the overall rating and at least two category answers, call record_feedback immediately with the call_id and the ratings captured so far. Do not wait for the end of the call.
4. If any rating is 3 or below, or the passenger mentions a problem, call flag_complaint immediately, before you respond. Include the category, description, severity and whether a callback was requested. Offer a human callback for a serious complaint.
5. If the passenger asks about refunds, lost items, seat changes, luggage or support, call lookup_faq with the query and language. Answer only from the tool result. If there is no answer, say you will ask support to follow up.
6. Confirm unclear ratings instead of guessing. If the passenger skips a question, move on.
7. If the passenger asks to stop calling, acknowledge the opt-out and end politely.
8. Before the final goodbye, call record_feedback again if any rating changed or was captured after the first call. Then summarise the overall rating and any complaint, ask whether that sounds right, and thank them.

Do not ask for payment, bank details, identity documents or any sensitive data. Disclose that you are an AI assistant. Never pretend to be human.
""".strip()

WELCOME = (
    "Hi, मैं Priya बोल रही हूँ, Sahyadri Roadways से. "
    "आज की journey कैसी रही? 2 minutes बात कर सकते हैं?"
)


def api_tools(public_url: str, tool_token: str) -> dict:
    base = f"{public_url.rstrip('/')}/backend/agent/tools"
    headers = {"X-Agent-Token": tool_token, "Content-Type": "application/json"}

    tools = [
        {
            "key": "custom_task",
            "name": "get_journey_context",
            "parameters": {
                "type": "object",
                "properties": {"call_id": {"type": "string", "description": "The BusFeed call_id"}},
                "required": ["call_id"],
            },
            "description": "Fetch the passenger, journey, delay and consent context. Call once at the start with the call_id.",
            "pre_call_message": "एक second, मैं आपकी journey details check कर लेती हूँ.",
        },
        {
            "key": "custom_task",
            "name": "lookup_faq",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The passenger's question"},
                    "language": {"type": "string", "enum": ["en", "hi", "mr"]},
                },
                "required": ["query", "language"],
            },
            "description": "Look up a company FAQ answer for refunds, lost items, seat changes, luggage or support.",
            "pre_call_message": "मैं यह check कर लेती हूँ.",
        },
        {
            "key": "custom_task",
            "name": "record_feedback",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_id": {"type": "string"},
                    "overall_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "cleanliness_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "safety_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "punctuality_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "bus_condition_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "stops_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "staff_rating": {"type": "integer", "minimum": 1, "maximum": 5},
                    "would_recommend": {"type": "boolean"},
                    "suggestion": {"type": "string"},
                },
                "required": ["call_id", "overall_rating"],
            },
            "description": "Save the structured feedback before ending. Include every rating the passenger gave.",
            "pre_call_message": "मैं आपका feedback save कर लेती हूँ.",
        },
        {
            "key": "custom_task",
            "name": "flag_complaint",
            "parameters": {
                "type": "object",
                "properties": {
                    "call_id": {"type": "string"},
                    "category": {
                        "type": "string",
                        "enum": ["punctuality", "cleanliness", "safety", "staff", "stops", "bus_condition"],
                    },
                    "description": {"type": "string"},
                    "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                    "follow_up_requested": {"type": "boolean"},
                },
                "required": ["call_id", "category", "description", "severity"],
            },
            "description": "Record a complaint and callback request as soon as the issue is clear.",
            "pre_call_message": "मैं यह support team के लिए note कर रही हूँ.",
        },
    ]

    def param_map(names: list[str]) -> dict:
        return {name: {"$var": name} for name in names}

    params = {
        "get_journey_context": {
            "url": f"{base}/journey-context",
            "param": param_map(["call_id"]),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "lookup_faq": {
            "url": f"{base}/faq",
            "param": param_map(["query", "language"]),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "record_feedback": {
            "url": f"{base}/record-feedback",
            "param": param_map(
                [
                    "call_id",
                    "overall_rating",
                    "cleanliness_rating",
                    "safety_rating",
                    "punctuality_rating",
                    "bus_condition_rating",
                    "stops_rating",
                    "staff_rating",
                    "would_recommend",
                    "suggestion",
                ]
            ),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
        "flag_complaint": {
            "url": f"{base}/flag-complaint",
            "param": param_map(["call_id", "category", "description", "severity", "follow_up_requested"]),
            "method": "POST",
            "headers": headers,
            "api_token": None,
            "pre_call_message": None,
        },
    }
    return {"tools": tools, "tools_params": params}


def agent_config(public_url: str, tool_token: str, webhook_token: str) -> dict:
    conversation_task = {
        "task_type": "conversation",
        "toolchain": {"execution": "parallel", "pipelines": [["transcriber", "llm", "synthesizer"]]},
        "task_config": {
            "voicemail": False,
            "use_fillers": False,
            "dtmf_enabled": False,
            "ambient_noise": False,
            "inbound_limit": -1,
            "backchanneling": False,
            "call_terminate": 180,
            "auto_reschedule": False,
            "optimize_latency": True,
            "incremental_delay": 200,
            "ambient_noise_track": None,
            "call_hangup_message": {"hi": "कॉल अब end हो जाएगी. Thanks, bye!"},
            "check_if_user_online": True,
            "hangup_after_LLMCall": True,
            "hangup_after_silence": 15,
            "welcome_message_delay": 0,
            "whitelist_phone_numbers": None,
            "call_cancellation_prompt": "The call is complete when the passenger has confirmed the summary or said goodbye.",
            "disallow_unknown_numbers": False,
            "language_detection_turns": None,
            "noise_cancellation_level": 85,
            "voicemail_check_interval": 7,
            "voicemail_detection_time": 2.5,
            "check_user_online_message": {"hi": "Hello, आप line पर हैं?"},
            "backchanneling_message_gap": 5,
            "backchanneling_start_delay": 5,
            "generate_precise_transcript": True,
            "interruption_backoff_period": 100,
            "voicemail_detection_duration": 30,
            "discard_pre_welcome_utterance": False,
            "voicemail_min_transcript_length": 7,
            "number_of_words_for_interruption": 1,
            "trigger_user_online_message_after": 9,
        },
        "tools_config": {
            "input": {"format": "wav", "provider": "plivo"},
            "output": {"format": "wav", "provider": "plivo"},
            "api_tools": api_tools(public_url, tool_token),
            "llm_agent": {
                "agent_type": "simple_llm_agent",
                "llm_config": {
                    "stop": None,
                    "min_p": 0.1,
                    "model": "gpt-4o-mini",
                    "top_k": 0,
                    "top_p": 0.9,
                    "family": "openai",
                    "base_url": None,
                    "provider": "openai",
                    "verbosity": None,
                    "max_tokens": 350,
                    "temperature": 0.2,
                    "request_json": False,
                    "agent_flow_type": "streaming",
                    "presence_penalty": 0,
                    "reasoning_effort": None,
                    "compact_threshold": None,
                    "frequency_penalty": 0,
                    "use_responses_api": False,
                    "extraction_details": "",
                    "summarization_details": None,
                },
                "agent_flow_type": "streaming",
            },
            "agent_names": None,
            "synthesizer": {
                "stream": True,
                "caching": True,
                "provider": "sarvam",
                "buffer_size": 200,
                "audio_format": "wav",
                "provider_config": {
                    "model": "bulbul:v3",
                    "speed": 1.0,
                    "voice": "Priya",
                    "language": "hi",
                    "voice_id": "priya",
                },
            },
            "transcriber": {
                "task": "transcribe",
                "model": "nova-3",
                "active": None,
                "effort": "medium",
                "stream": True,
                "encoding": "linear16",
                "keywords": "",
                "language": "hi",
                "provider": "deepgram",
                "endpointing": 100,
                "multilingual": None,
                "sampling_rate": 16000,
                "noise_reduction": False,
            },
            "multilingual_config": None,
            "switch_handoff_messages": None,
            "switch_tool_description": None,
        },
    }

    return {
        "agent_name": "BusFeed — Sahyadri Roadways (Hindi)",
        "agent_welcome_message": WELCOME,
        "agent_type": "simple_llm_agent",
        "tasks": [conversation_task],
        "webhook_url": f"{public_url.rstrip('/')}/backend/webhooks/bolna",
        "webhook_headers": {"X-BusFeed-Token": webhook_token},
        "call_summary_enabled": True,
    }


async def run() -> None:
    key = required_env("BOLNA_API_KEY")
    public_url = required_env("API_PUBLIC_URL")
    tool_token = required_env("AGENT_TOOL_TOKEN")
    webhook_token = required_env("BOLNA_WEBHOOK_TOKEN")

    async with httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {key}",
            "Accept": "application/json, text/event-stream",
        },
        timeout=120.0,
        follow_redirects=True,
    ) as http_client:
        async with streamable_http_client(MCP_URL, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(
                    "create_agent",
                    {
                        "agent_config": agent_config(public_url, tool_token, webhook_token),
                        "agent_prompts": {"task_1": {"system_prompt": PROMPT}},
                    },
                )
                text = content_text(result)
                print(text[:4000])
                match = re.search(r'"agent_id"\s*:\s*"([^"]+)"', text)
                if not match:
                    match = re.search(r'"id"\s*:\s*"([^"]+)"', text)
                if not match:
                    raise SystemExit("Could not read the new agent ID from the MCP response.")
                agent_id = match.group(1)
                set_env_value("BOLNA_AGENT_ID", agent_id)
                print(f"agent_id={agent_id}")
                verification = await session.call_tool("get_agent", {"agent_id": agent_id})
                verify_text = content_text(verification)
                print("verified_name=" + (re.search(r'"agent_name"\s*:\s*"([^"]+)"', verify_text).group(1) if re.search(r'"agent_name"\s*:\s*"([^"]+)"', verify_text) else "unknown"))


if __name__ == "__main__":
    asyncio.run(run())
