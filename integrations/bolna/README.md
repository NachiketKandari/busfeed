# Bolna integration

The Bolna agent is versioned as code. `agent/agent.json` is the source of truth
for the agent configuration and `agent/prompt.md` is the system prompt. Changes
to the pilot agent are made here first, committed, and then applied to Bolna.

## Layout

| Path | Purpose |
| --- | --- |
| `agent/agent.json` | Agent name, welcome message, tasks, transcriber, LLM, voice, four HTTP tools, webhook and headers |
| `agent/prompt.md` | `task_1` system prompt |
| `agent/README.md` | Placeholder and sync rules |
| `tools.md` | The HTTP contract the agent calls |
| `README.md` | This file |

Deployment values are written as `${NAME}` placeholders and rendered from
`.env` only when an agent is created or checked:

- `${API_PUBLIC_URL}` — the named tunnel origin, for example `https://busfeed-pilot.example.com`
- `${AGENT_TOOL_TOKEN}` — shared secret in the `X-Agent-Token` header
- `${BOLNA_WEBHOOK_TOKEN}` — shared secret in the `X-Bolna-Webhook-Token` header

No agent id, phone number, token or tunnel hostname is committed.

## Commands

```bash
# Create a new agent from the committed spec and write BOLNA_AGENT_ID to .env
python scripts/create_pilot_agent.py

# Compare the live agent with the repo; exit 1 on drift
python scripts/sync_bolna_agent.py check

# Capture an agent edited in the Bolna UI back into the repo
python scripts/sync_bolna_agent.py export

# Apply supported changes (name, welcome, webhook URL, prompt, voice)
python scripts/sync_bolna_agent.py apply
```

`check` reports secret drift only as "differs from AGENT_TOOL_TOKEN in .env"; it
never prints the value. `export` refuses to overwrite the pilot spec when the
live agent has a different name, unless `--force` is passed.

`apply` cannot change tool definitions, transcriber settings or LLM settings
because Bolna's MCP `update_agent` tool does not accept those fields. Change
those in `agent.json` and create a new agent, or edit the live agent in Bolna and
run `export`. The webhook and tool header tokens cannot be rotated through
`update_agent` either.

## Required environment

```text
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...             # written by create_pilot_agent.py
BOLNA_WEBHOOK_TOKEN=...
AGENT_TOOL_TOKEN=...
API_PUBLIC_URL=https://...     # named tunnel origin, no trailing slash or path
BOLNA_FROM_NUMBER=...          # optional; account default otherwise
```

The public host must route only these paths to FastAPI:

```text
${API_PUBLIC_URL}/api/agent/tools/pilot/trip-context
${API_PUBLIC_URL}/api/agent/tools/pilot/record-feedback
${API_PUBLIC_URL}/api/agent/tools/pilot/flag-stop-mismatch
${API_PUBLIC_URL}/api/agent/tools/pilot/flag-safety
${API_PUBLIC_URL}/api/webhooks/bolna
```

## Live call path

`POST /api/calls/live` is the explicit one-off test entry point. The worker is
the normal path: a conductor marks a stop arrived, the manifest passengers for
that stop become call jobs, and each job dials eight minutes after arrival with
one retry after ten more minutes.

A live attempt stays `dialing` until the terminal Bolna webhook. The webhook is
stored gzip-compressed in `stored_webhooks`, then processed into feedback, one
issue and any mismatch or safety alert. Agent tool evidence wins; post-call
processing only fills gaps.

## Verification checklist

- [ ] `python scripts/sync_bolna_agent.py check` says `in sync`
- [ ] The four pilot tools are attached and use `X-Agent-Token`
- [ ] The webhook URL ends in `/api/webhooks/bolna`
- [ ] `BOLNA_WEBHOOK_TOKEN` matches the `X-Bolna-Webhook-Token` header
- [ ] One real allowlisted call connects
- [ ] Transcript, feedback and any issue appear in the ops workspace
- [ ] A repeated webhook does not duplicate feedback
- [ ] No seeded or synthetic number is ever dialled
