# BusFeed

**Every journey ends with a conversation.**

BusFeed is a voice-first passenger feedback platform for bus operators. When a conductor marks a stop, BusFeed calls the allowlisted riders who were meant to get off there, has a short conversation in English, natural Hinglish or code-switched Marathi, and turns the call into feedback, issues and operations alerts.

Built for the Wispr × Scaler hackathon, starting with intercity bus travel. The voice is deliberately conversational: Hindi uses everyday Hinglish and Marathi uses natural, code-switched Marathi, not textbook or Sanskritised language.

> **Status:** working prototype. The dashboard, seeded data, FastAPI agent tools, mock voice simulator, call records, complaints and campaign settings are implemented. Docker Compose is verified locally and in GitHub Actions. A 2:35 product demo and a PDF pitch deck are included. The live Bolna agent is created and verified through the remote MCP, and a real test call connected successfully. The first live call missed the final feedback-save tool, so a post-call fallback and a hardened prompt were added.
>
> **Build in progress:** the clean-subset schema, seed, conductor flow, mock/live call worker and ops workspace (M0–M5) are in place on Alembic, with local SQLite and Turso/libSQL support. M5's live Bolna path, pilot agent tools, webhook and named-tunnel config are implemented; one real allowlisted call is pending the tunnel hostname and tester confirmation. Legacy demo routes remain accessible by URL until M7 removes them.

## The loop

1. The conductor marks a stop as reached in the mobile view.
2. BusFeed matches the manifest and queues calls only for allowlisted live testers whose destination is that stop.
3. Eight minutes later the worker places one call attempt.
4. The conversation confirms the stop, captures an overall rating, what went well or wrong, one issue and an optional callback.
5. A no-answer gets exactly one retry after 10 minutes. A stop mismatch or safety concern raises an ops alert.
6. Feedback, issues and alerts appear in the ops workspace. Legacy demo routes remain reachable by URL until M7 removes them.

## What works now

- **Ops Home** — urgent strip for stop mismatch and safety alerts, an attention queue of unresolved issues, today’s trips, recent rider feedback and live pilot controls.
- **Feedback** — a filterable feedback list and a call detail page with the rider’s own words, masked contact data, stop confirmation, callback request, issue and linked alerts. No seven-rating grid.
- **Issues** — a filterable queue and an issue detail page with the call evidence, transcript, linked alerts and a note history. Resolution requires an owner and an action note; reopening keeps the history.
- **Trips** — a trip board and detail page with conductor, bus, stop timeline, manifest, masked phone numbers, call jobs and attempts, issues, alerts and conductor exceptions.
- **Conductor mobile view** — mark stop arrival, record exceptions and raise alerts. Arrival creates call jobs only for allowlisted live testers destined for that stop.
- **Call worker** — a separate process polls due jobs, places a mock or live Bolna attempt, retries a no-answer once after 10 minutes, and exposes a heartbeat. The kill switch cancels scheduled and queued work.
- **Live Bolna path** — the pilot agent calls four token-protected tools (trip context, record feedback, flag stop mismatch, flag safety). The webhook finalizes the attempt and transcript. A live attempt stays dialing until the terminal webhook, and recovery leaves it alone for 30 minutes instead of redialling.
- **Post-call capture** — the full terminal webhook is stored gzip-compressed in `stored_webhooks` (not as raw JSON on every row). Explicit Bolna `extracted_data` is processed into feedback, one issue and any stop-mismatch or safety alert; if structured data is absent, a conservative "N out of 5" transcript fallback records only the rating and summary. Agent tool evidence wins over the post-call fallback. `scripts/inspect_webhook.py` decompresses a stored payload for debugging.
- **Demo use cases** — a local historical trip covers clean, punctuality, cleanliness, stop mismatch, safety, resolved staff, a no-answer retry and a failed dial, with the same tool trace the live agent produces. See [docs/planning/demo-use-cases.md](docs/planning/demo-use-cases.md).
- **Legacy surfaces** — the original overview, journeys, passengers, call records, simulator and campaign settings remain by URL for the local demo until M7 removes them. They are not in the primary ops navigation.

The local demo seeds one active pilot trip and one completed historical trip with labelled simulator calls, feedback, issues, alerts, a retry and a failed dial. Synthetic riders are never dialled. Live testers are privately allowlisted.

## Stack

- **Next.js 16** web app: ops desktop and conductor mobile in one responsive app
- **FastAPI** API, agent tools, simulator, webhook and business logic
- **Worker** separate process for durable call jobs, retries and the live Bolna provider
- **SQLAlchemy** data layer
- **SQLite** for the zero-key local and Docker demo
- **Turso / libSQL** optional hosted SQLite
- **Supabase / PostgreSQL** optional hosted Postgres via `DATABASE_URL`
- **Bolna** live outbound calling and multilingual voice orchestration
- **Cloudflare Tunnel** optional named-tunnel profile for the two Bolna paths only
- **Docker Compose** one-command startup for web, API and worker

The data layer defaults to SQLite so judges can start the app with no secrets. Docker Compose also defaults to SQLite (`DB_BACKEND=sqlite`); set `DB_BACKEND=turso` plus the Turso variables only for the hosted pilot. Supabase is a Postgres connection-string change. See [docs/architecture.md](docs/architecture.md).

## Quickstart

```bash
cd BusFeed
docker compose up --build
```

Open **http://localhost:3000** for the ops workspace. The primary routes are:

- `/` — ops home
- `/feedback` and `/feedback/[id]` — rider feedback and call evidence
- `/issues` and `/issues/[id]` — issue queue and resolution
- `/trips` and `/trips/[id]` — trip board and full trip detail
- `/conductor` — mobile conductor view

The demo starts with seeded data, the active conductor trip, one completed historical trip and mock calling. No `.env` file and no API keys are needed. Docker Compose runs the web app, API and call worker, and stores SQLite in the `busfeed-data` volume. Docker Desktop with WSL2 is required on Windows.

To use a hosted Turso database instead, add `DB_BACKEND=turso` plus `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` to your private `.env` before starting Compose. To force local SQLite even when Turso variables exist, set `DB_BACKEND=sqlite`.

The local SQLite demo seeds the clean pilot trip automatically. Calls start paused; resume them through the web proxy before expecting the worker to dial:

```bash
curl -X POST http://localhost:3000/backend/pilot/resume
```

For a mock worker demo, set `LIVE_TESTER_NUMBERS` to any E.164 placeholder (for example `+919000000001`); the mock provider never uses the telephone network. If you add that variable after the local demo volume already exists, reset the volume (`docker compose down -v`) or run `python -m app.seed_clean --reset --yes` so the manifest picks up the tester number.

### Local development

API:

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
# Only when DB_BACKEND=turso (or auto with TURSO_DATABASE_URL set):
pip install -r requirements-turso.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Worker:

```bash
cd apps/api
python -m app.worker
```

Use `python -m app.worker --once` for a single poll cycle. The worker needs the API's migrations to be applied; starting the API first is the simplest path.

Web:

```bash
cd apps/web
npm ci
npm run dev
```

The web app proxies `/backend/*` to FastAPI using `API_INTERNAL_URL` (default `http://127.0.0.1:8000`). The browser never calls FastAPI directly.

### Tests

```bash
cd apps/api
python -m pytest
```

The test suite covers the API, full Hindi and Marathi simulator conversations, opt-out handling, webhook idempotency, the post-call feedback fallback, the clean-subset seed, conductor matching/idempotency/kill switch, the worker retry/terminal-state/recovery paths, the live Bolna provider, the pilot agent tools and token gates, live-call webhook finalization, the one-retry policy, the allowlist and demo-number gates, ops home/feedback/issues/trips APIs, issue resolution rules, alert acknowledgement/resolution, the database backend switch and the Alembic upgrade path.

### Clean-subset pilot seed

```bash
cd apps/api
python -m app.seed_clean
```

This creates one trip, nine stops, a ten-passenger manifest, two labelled live testers and a private allowlist entry for each configured number. It is idempotent. To recreate only the clean-subset rows:

```bash
python -m app.seed_clean --reset --yes
```

For the local ops demo, add a completed historical trip with simulator feedback, issues and alerts:

```bash
python -m app.seed_clean --with-ops-demo
```

Docker Compose enables this with `SEED_OPS_DEMO=true` on local SQLite. It is never applied to the hosted Turso pilot.

## Live pilot path

M5 turns the same worker into a real Bolna caller. Do this only for the private
pilot, never on a public dashboard.

1. **Named tunnel.** Follow [infra/cloudflared/README.md](infra/cloudflared/README.md). The tunnel routes only `/api/agent/tools/pilot/*` and `/api/webhooks/bolna` to FastAPI; the ops and conductor UI return 404 from the public hostname.
2. **Private configuration.** In `.env`, set `API_PUBLIC_URL` to the tunnel origin, generate `AGENT_TOOL_TOKEN` and `BOLNA_WEBHOOK_TOKEN`, set `BOLNA_API_KEY`, `LIVE_TESTER_NUMBERS` and `TEST_PHONE_NUMBER`. Keep `DEMO_MODE=true` to lock dialling to the test number; set it to `false` only when the private allowlist is the intended gate.
3. **Create the pilot agent.** The full agent configuration is versioned at `integrations/bolna/agent/agent.json` and the prompt at `integrations/bolna/agent/prompt.md`:
   ```bash
   python scripts/create_pilot_agent.py
   ```
   The script creates the agent with the four pilot tools, points its webhook at `API_PUBLIC_URL/api/webhooks/bolna`, and writes `BOLNA_AGENT_ID` back to `.env` without printing the full id. After any agent change, run `python scripts/sync_bolna_agent.py check` to catch drift between the repo and the live agent.
4. **Start the live stack.** Set `CALL_MODE=live` and `WORKER_PROVIDER=bolna`, then start the API and worker. `GET /api/integrations/status` should report `live_call_ready: true`.
5. **One real call.** Resume calls, mark the tester's stop arrived in the conductor view, and wait eight minutes. The worker places one Bolna attempt; the agent calls the four tools; the webhook finalizes the transcript. A no-answer gets one retry after ten minutes. The ops trip page shows the countdown and a **Reschedule now** button that overrides the wait and dials on the next worker pass.
6. **Stop immediately** with the ops Pause calls button. It cancels scheduled and queued jobs and prevents new dials; it does not hang up a call already in progress.

Only numbers on the private allowlist can be dialled, and demo mode additionally locks the dial to `TEST_PHONE_NUMBER`. Synthetic manifest numbers are blocked at scheduling and again immediately before dialling.

Open **http://localhost:3000/conductor** for the mobile conductor view.

Calls start paused. `LIVE_TESTER_NUMBERS` controls which real numbers can be dialled; synthetic manifest numbers are never allowlisted. On a local SQLite database the clean trip is seeded at API startup when `SEED_PILOT_DATA=true`.

The worker uses the deterministic mock provider by default. `WORKER_PROVIDER=bolna` switches to the live pilot provider. `MOCK_CALL_OUTCOME=answered|no_answer|failed` selects the mock outcome; `WORKER_POLL_SECONDS` controls the poll interval. A due job becomes one `CallAttempt`. A no-answer or provider failure gets exactly one retry after 10 minutes. A worker restart requeues a claimed-but-not-started job and fails a job that was already dialing instead of redialling it. A live attempt with a Bolna execution id stays dialing until its terminal webhook; recovery leaves it alone for `WORKER_LIVE_STALE_SECONDS`.

## Environment

Copy `.env.example` to `.env` only when you need to override the demo. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DB_BACKEND` | `auto` (default), `sqlite`, or `turso`; Docker defaults to `sqlite` |
| `CALL_MODE` | `mock` (default) or `live` |
| `CALL_DELAY_MINUTES` | Minutes between a stop arrival and the first call, default 8; ops can override one job with Reschedule now |
| `DATABASE_URL` | SQLite by default; set a Supabase/Postgres URL for hosted Postgres |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Turso/libSQL for the hosted private pilot; local SQLite remains the default |
| `SEED_PILOT_DATA` | Seed the clean pilot trip on local SQLite at startup |
| `WORKER_PROVIDER` | `mock` (default) or `bolna` for the live pilot |
| `MOCK_CALL_OUTCOME` | `answered`, `no_answer`, or `failed` for worker tests/demos |
| `WORKER_POLL_SECONDS` | Worker poll interval, default 3 seconds |
| `WORKER_HEARTBEAT_SECONDS` | Minimum interval between heartbeat writes, default 15 seconds |
| `WORKER_HEARTBEAT_STALE_SECONDS` | Age after which the worker is reported unhealthy |
| `WORKER_LIVE_STALE_SECONDS` | How long recovery leaves a live call with a provider id alone, default 1800 |
| `WEBHOOK_STORE_PAYLOADS` | Store the full terminal webhook gzip-compressed, default true |
| `WEBHOOK_PAYLOAD_STATUSES` | Statuses captured in full, default `completed,no_answer,failed,declined` |
| `WEBHOOK_GZIP_LEVEL` | Compression level for stored payloads, default 6 |
| `WEBHOOK_PAYLOAD_MAX_BYTES` | Skip storage above this raw size, default 10 MB; 0 disables |
| `BOLNA_API_KEY` | Bolna live calling |
| `BOLNA_AGENT_ID` | Pilot agent created from `integrations/bolna/agent/` by `scripts/create_pilot_agent.py` |
| `BOLNA_FROM_NUMBER` | Optional Bolna outbound number |
| `BOLNA_WEBHOOK_TOKEN` | Required shared secret for pilot webhooks |
| `BOLNA_HTTP_TIMEOUT_SECONDS` | Bolna API timeout, default 30 seconds |
| `AGENT_TOOL_TOKEN` | Required shared secret for pilot agent tools |
| `API_PUBLIC_URL` | Named-tunnel origin used in the pilot tool and webhook URLs |
| `TEST_PHONE_NUMBER` | Real E.164 number for an explicit live test call |
| `LIVE_TESTER_NUMBERS` | Comma-separated E.164 numbers allowed to receive pilot calls |

Only numbers on the private pilot allowlist can be dialled. Synthetic manifest numbers are blocked.

## Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js app: ops desktop + conductor mobile
│   └── api/                    # FastAPI service, worker, tests and seed data
├── integrations/bolna/         # versioned agent spec, prompt and tool contract
├── infra/cloudflared/          # named-tunnel config example and setup
├── docs/                       # architecture, planning, demo script, pitch notes
├── docker-compose.yml
├── .env.example
└── README.md
```

## Credentials and security

- No API key is required for the demo.
- `.env` is ignored; only `.env.example` is committed.
- Live Bolna calls never use the synthetic seeded numbers.
- Webhooks are validated with Pydantic and can require a shared-secret header.
- Agent tools can require `X-Agent-Token`.
- The prototype has no admin authentication because it only contains mock data. Do not put real passenger data behind it without adding authentication.

## Known gaps

- M5's live path is implemented and covered by the local suite. One real allowlisted call is still pending the named tunnel hostname and tester confirmation.
- The earlier prototype agent and real-call evidence are separate from the clean pilot agent. Run `scripts/create_pilot_agent.py` to create the agent that uses the four M5 tools.
- The natural Hinglish/Marathi prompt has not yet passed a live Marathi quality test; M6 either verifies it or marks Marathi as a Hindi fallback.
- M4's ops pages replace the primary navigation, but the old dashboard routes still exist until M7.
- Live calls are locked to the configured `TEST_PHONE_NUMBER` in demo mode, so a public dashboard cannot dial arbitrary numbers.
- Turso requires the optional `requirements-turso.txt` build; local SQLite is the default and tested path.
- Agent summaries are template-based in mock mode; live Bolna summaries come from the provider payload.
- The prototype does not integrate with a real booking system.
- No app-level authentication, billing or multi-tenant onboarding yet.

## Documentation

- [Architecture](docs/architecture.md)
- [Milestones](docs/planning/milestones.md)
- [Demo use cases](docs/planning/demo-use-cases.md)
- [Pilot agent spec](integrations/bolna/agent/agent.json)
- [Pilot agent prompt](integrations/bolna/agent/prompt.md)
- [Named tunnel setup](infra/cloudflared/README.md)
- [Pilot demo flow](docs/demo-flow.md) - step-by-step 7-minute walkthrough and speak track
- [Live call runbook](docs/live-call-runbook.md) - named tunnel, allowlist, agent creation and pre-flight call
- [Pilot demo deck v1](docs/BusFeed_Demo_Deck_v1.pdf) - 10-slide PDF, human-voice cut
- [Pilot demo deck v0](docs/BusFeed_Demo_Deck_v0.pdf) - first cut
- [Submission checklist](docs/submission.md)
- [Earlier three-minute demo script](docs/demo-script.md)
- [Demo video](docs/demo/BusFeed_Demo.mp4) - earlier generated screen recording with synthetic narration
- [Earlier pitch deck outline](docs/pitch-deck.md)
- [Earlier pitch deck PDF](docs/BusFeed_Pitch_Deck.pdf)
