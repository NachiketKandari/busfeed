# Bolna integration

This folder prepares the BusFeed voice agent for Bolna. The application already contains the live REST adapter and webhook handler; this layer is the agent-side contract.

## Status

- Mock simulator: **working and tested**.
- Bolna live adapter: **implemented**.
- Bolna MCP: **used to create and verify the BusFeed agent** (`BusFeed — Sahyadri Roadways (Hindi)`).
- Agent status: **processed**.
- Public agent tools and webhook URL: **reachable through the current tunnel**.
- Real outbound test call: **connected**. The transcript, language switching, journey-context tool and FAQ tool were verified. The agent missed the final `record_feedback` call before the passenger hung up; a post-call fallback recovered the structured record and the prompt was hardened.
- Voice style: **updated** to everyday Hinglish and code-switched Marathi, with explicit examples that avoid Sanskritised Hindi and literary Marathi in the prompt and welcome message.

The live path is now verified end-to-end for call, transcript and webhook. The remaining quality item is making the in-call save tool fire reliably on every call; the fallback prevents empty dashboard records in the meantime.

## Required environment

```text
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...
BOLNA_FROM_NUMBER=...          # optional; otherwise use the account default
BOLNA_WEBHOOK_TOKEN=...        # shared secret for webhook auth
AGENT_TOOL_TOKEN=...           # shared secret for tool calls
API_PUBLIC_URL=https://...     # public web origin, not the internal API port
TEST_PHONE_NUMBER=+91...       # real number for the explicit test call
```

Local live testing needs a public tunnel to the Next.js app on port 3000, for example a cloudflared quick tunnel. The generated URLs are:

```text
https://<tunnel>/backend/agent/tools/journey-context
https://<tunnel>/backend/agent/tools/faq
https://<tunnel>/backend/agent/tools/record-feedback
https://<tunnel>/backend/agent/tools/flag-complaint
https://<tunnel>/backend/webhooks/bolna
```

## Create and verify with Bolna MCP

The official remote MCP is:

```text
https://mcp.bolna.ai/api/mcp
Authorization: Bearer <BOLNA_API_KEY>
```

Suggested sequence once access exists:

1. `list_agents` to check for an existing BusFeed agent.
2. Create or update an agent with `agent_prompt.md`.
3. Attach the four HTTP tools from `tools.md`.
4. Set the webhook URL and the `X-BusFeed-Token` custom header.
5. `get_agent` and verify the prompt, languages, tools and webhook.
6. Use the simulator once more before spending a credit.
7. Place one real test call to `TEST_PHONE_NUMBER`.
8. Read the execution/transcript and compare it with the dashboard record.
9. Check the complaint and feedback rows in the database.

## Live call API

`POST /api/calls/live`

```json
{
  "journey_id": "jny_2060",
  "phone_number": "+919876543210",
  "language": "hi",
  "confirm": true
}
```

The API rejects seeded demo numbers, missing consent, incomplete journeys, missing credentials and any number other than the configured `TEST_PHONE_NUMBER` in demo mode. This keeps the public tunnel from spending the account balance on arbitrary numbers.

## What the app sends to Bolna

```json
{
  "agent_id": "<BOLNA_AGENT_ID>",
  "recipient_phone_number": "+919876543210",
  "user_data": {
    "call_id": "call_live_...",
    "journey_id": "jny_2060",
    "passenger_name": "Aarav",
    "company_name": "Sahyadri Roadways",
    "route": "Pune → Mumbai",
    "delay_minutes": 25,
    "language": "hi"
  }
}
```

## Verification checklist

- [ ] Agent reads back with the expected prompt and languages.
- [ ] All four agent tools are attached.
- [ ] Webhook URL is the public `/backend/webhooks/bolna` route.
- [ ] `BOLNA_WEBHOOK_TOKEN` is set and the custom header matches.
- [ ] One real test call connects.
- [ ] Transcript and structured feedback appear in the dashboard.
- [ ] A repeated webhook does not duplicate feedback.
- [ ] No seeded number is ever dialled.
