# BusFeed

**Every journey ends with a conversation.**

BusFeed is a voice-first passenger feedback platform for bus operators. When a conductor marks a stop, BusFeed calls the allowlisted riders who were meant to get off there, has a short conversation in English, natural Hinglish or code-switched Marathi, and turns the call into feedback, issues and operations alerts.

Built for the Wispr × Scaler hackathon, starting with intercity bus travel. The voice is deliberately conversational: Hindi uses everyday Hinglish and Marathi uses natural, code-switched Marathi, not textbook or Sanskritised language.

> **Status:** working prototype. The dashboard, seeded data, FastAPI agent tools, mock voice simulator, call records, complaints and campaign settings are implemented. Docker Compose is verified locally and in GitHub Actions. A 2:35 product demo and a PDF pitch deck are included. The live Bolna agent is created and verified through the remote MCP, and a real test call connected successfully. The first live call missed the final feedback-save tool, so a post-call fallback and a hardened prompt were added.
>
> **Build in progress:** the clean-subset schema, seed, conductor flow, mock call worker and ops workspace (M0–M4) are in place on Alembic, with local SQLite and Turso/libSQL support. The live Bolna path is next. Legacy demo routes remain accessible by URL until M7 removes them.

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
- **Call worker** — a separate process polls due jobs, places one mock attempt, retries a no-answer once after 10 minutes, and exposes a heartbeat. The kill switch cancels scheduled and queued work.
- **Legacy surfaces** — the original overview, journeys, passengers, call records, simulator and campaign settings remain by URL for the local demo until M7 removes them. They are not in the primary ops navigation.

The local demo seeds one active pilot trip and one completed historical trip with labelled simulator calls, feedback, issues and alerts. Synthetic riders are never dialled. Live testers are privately allowlisted.

## Stack

- **Next.js 16** web app: conductor mobile pages now, ops desktop pages in M4
- **FastAPI** API, agent tools, simulator, webhook and business logic
- **Worker** separate process for durable call jobs and retries
- **SQLAlchemy** data layer
- **SQLite** for the zero-key local and Docker demo
- **Turso / libSQL** optional hosted SQLite
- **Supabase / PostgreSQL** optional hosted Postgres via `DATABASE_URL`
- **Bolna** live outbound calling and multilingual voice orchestration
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

The test suite covers the API, full Hindi and Marathi simulator conversations, opt-out handling, webhook idempotency, the post-call feedback fallback, the clean-subset seed, conductor matching/idempotency/kill switch, the worker retry/terminal-state/recovery paths, the ops home/feedback/issues/trips APIs, issue resolution rules, alert acknowledgement/resolution, the database backend switch and the Alembic upgrade path.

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

Open **http://localhost:3000/conductor** for the mobile conductor view.

Calls start paused. `LIVE_TESTER_NUMBERS` controls which real numbers can be dialled; synthetic manifest numbers are never allowlisted. On a local SQLite database the clean trip is seeded at API startup when `SEED_PILOT_DATA=true`.

The worker uses the deterministic mock provider in M3. `MOCK_CALL_OUTCOME=answered|no_answer|failed` selects the outcome; `WORKER_POLL_SECONDS` controls the poll interval. A due job becomes one `CallAttempt`. A no-answer or provider failure gets exactly one retry after 10 minutes. A worker restart requeues a claimed-but-not-started job and fails a job that was already dialing instead of redialling it.

## Environment

Copy `.env.example` to `.env` only when you need to override the demo. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DB_BACKEND` | `auto` (default), `sqlite`, or `turso`; Docker defaults to `sqlite` |
| `CALL_MODE` | `mock` (default) or `live` |
| `DATABASE_URL` | SQLite by default; set a Supabase/Postgres URL for hosted Postgres |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Turso/libSQL for the hosted private pilot; local SQLite remains the default |
| `SEED_PILOT_DATA` | Seed the clean pilot trip on local SQLite at startup |
| `WORKER_PROVIDER` | `mock` in M3; the live Bolna provider arrives in M5 |
| `MOCK_CALL_OUTCOME` | `answered`, `no_answer`, or `failed` for worker tests/demos |
| `WORKER_POLL_SECONDS` | Worker poll interval, default 3 seconds |
| `WORKER_HEARTBEAT_SECONDS` | Minimum interval between heartbeat writes, default 15 seconds |
| `WORKER_HEARTBEAT_STALE_SECONDS` | Age after which the worker is reported unhealthy |
| `BOLNA_API_KEY` | Bolna live calling |
| `BOLNA_AGENT_ID` | Bolna agent created/verified with the MCP or API |
| `BOLNA_WEBHOOK_TOKEN` | Shared secret for inbound webhooks |
| `AGENT_TOOL_TOKEN` | Shared secret for Bolna agent tool calls |
| `API_PUBLIC_URL` | Public web origin used in agent tool and webhook URLs |
| `TEST_PHONE_NUMBER` | Real E.164 number for an explicit live test call |
| `LIVE_TESTER_NUMBERS` | Comma-separated E.164 numbers allowed to receive pilot calls |

Only numbers on the private pilot allowlist can be dialled. Synthetic manifest numbers are blocked.

## Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js app: ops desktop + conductor mobile
│   └── api/                    # FastAPI service, worker, tests and seed data
├── integrations/bolna/         # agent prompt and tool contract
├── docs/                       # architecture, demo script, pitch notes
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

- The live Bolna agent is created and verified. A real test call connected and used journey context and FAQ tools; the agent missed its final feedback-save tool call on that first run.
- A webhook/backfill fallback now derives structured feedback from Bolna's summary and transcript. The agent prompt has been hardened to save feedback earlier.
- The natural Hinglish/Marathi prompt and welcome message have been updated in Bolna, but have not yet been tested on a second live call.
- M3's worker uses the mock provider only. The live Bolna provider, agent tools and webhook for the clean schema are M5.
- M4's ops pages replace the primary navigation, but the old dashboard routes still exist until M7.
- Live calls are locked to the configured `TEST_PHONE_NUMBER` in demo mode, so a public dashboard cannot dial arbitrary numbers.
- Turso requires the optional `requirements-turso.txt` build; local SQLite is the default and tested path.
- Agent summaries are template-based in mock mode; live Bolna summaries come from the provider payload.
- The prototype does not integrate with a real booking system.
- No app-level authentication, billing or multi-tenant onboarding yet.

## Documentation

- [Architecture](docs/architecture.md)
- [Submission checklist](docs/submission.md)
- [Demo script](docs/demo-script.md)
- [Demo video](docs/demo/BusFeed_Demo.mp4) — generated screen recording with synthetic narration
- [Pitch deck outline](docs/pitch-deck.md)
- [Pitch deck PDF](docs/BusFeed_Pitch_Deck.pdf)
