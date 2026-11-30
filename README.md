# BusFeed

**Every journey ends with a conversation.**

BusFeed is a voice-first passenger feedback platform for bus operators. When a conductor marks a stop, BusFeed calls the riders who were meant to get off there, has a short conversation in English, natural Hinglish or code-switched Marathi, and turns the call into feedback, issues and operations alerts.

Built for the Wispr × Scaler hackathon, starting with intercity bus travel. The voice is deliberately conversational: Hindi uses everyday Hinglish and Marathi uses natural, code-switched Marathi, not textbook or Sanskritised language.

> **Status:** working prototype. The dashboard, seeded data, FastAPI agent tools, mock voice simulator, call records, complaints and campaign settings are implemented. Docker Compose is verified locally and in GitHub Actions. A 2:35 product demo and a PDF pitch deck are included.
>
> **Build in progress:** the route → trip → passenger schema, conductor flow, mock/live call worker and ops workspace are in place on Alembic, with local SQLite and Turso/libSQL support. The live Bolna path, agent tools, webhook and named-tunnel config are implemented. Legacy prototype routes remain accessible by URL until M7 removes them.

## The loop

1. The conductor marks a stop as reached in the mobile view.
2. BusFeed matches the manifest and queues a call for every rider whose destination is that stop.
3. Eight minutes later the worker places one call attempt.
4. The conversation confirms the stop, captures an overall rating, what went well or wrong, one issue and an optional callback.
5. A no-answer gets exactly one retry after 10 minutes. A call that already connected is never retried automatically. A stop mismatch or safety concern raises an ops alert.
6. Feedback, issues and alerts appear in the ops workspace. Legacy prototype routes remain reachable by URL until M7 removes them.

## What works now

- **Ops Home** — urgent strip for stop mismatch and safety alerts, an attention queue of unresolved issues, today’s trips and recent rider feedback.
- **Feedback** — a filterable feedback list and a call detail page with the rider’s own words, masked contact data, stop confirmation, callback request, issue and linked alerts. No seven-rating grid.
- **Issues** — a filterable queue and an issue detail page with the call evidence, transcript, linked alerts and a note history. Resolution requires an owner and an action note; reopening keeps the history.
- **Routes** — a route defines the stop sequence and offsets from departure. Every bus scheduled on a route inherits those stops.
- **Trips** - a trip board and detail page with conductor, bus, stop timeline, manifest, masked phone numbers, call jobs and attempts, issues, alerts and conductor exceptions. Ops can schedule a bus, add a rider to the manifest, choose the destination and language, and press **Call now** to queue the outbound attempt immediately. Ops can also change the trip status or undo the last stop marked by the conductor; only the latest arrival can be undone, and queued calls for it are cancelled.
- **Trip activity log** - every status change, stop arrival or undo, rider edit, call queue, exception and alert acknowledgement is stored in `audit_events` and shown on a filterable per-trip page.
- **Conductor mobile view** - mark stop arrival, record exceptions and raise alerts. Arrival creates call jobs for every rider destined for that stop. Alerts are voice-first: tap the mic and speak in Hindi, Marathi, Kannada or English, and Sarvam (falling back to Deepgram) transcribes it. Typing is always available as a second tab.
- **Call worker** — a separate process polls due jobs, places a mock or live Bolna attempt, retries a no-answer once after 10 minutes, and exposes a heartbeat. The kill switch cancels scheduled and queued work.
- **Live Bolna path** — the agent calls four token-protected tools (trip context, record feedback, flag stop mismatch, flag safety). The webhook finalizes the attempt and transcript. A live attempt stays dialing until the terminal webhook, and recovery leaves it alone for 30 minutes instead of redialling.
- **Post-call capture** — the full terminal webhook is stored gzip-compressed in `stored_webhooks` (not as raw JSON on every row). Explicit Bolna `extracted_data` is processed into feedback, one issue and any stop-mismatch or safety alert; if structured data is absent, a conservative "N out of 5" transcript fallback records only the rating and summary. Agent tool evidence wins over the post-call fallback. `scripts/inspect_webhook.py` decompresses a stored payload for debugging.
- **Sample dataset** — a local historical trip covers clean, punctuality, cleanliness, stop mismatch, safety, resolved staff, a no-answer retry and a failed dial, with the same tool trace the live agent produces. See [docs/planning/demo-use-cases.md](docs/planning/demo-use-cases.md).
- **Legacy surfaces** — the original overview, journeys, passengers, call records, simulator and campaign settings remain by URL for local development until M7 removes them. They are not in the primary ops navigation.

The local seed creates one route, its stops and one active trip. Calls are placed for riders on the manifest.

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
- **Rotating logs** stdout plus size-rotated files, with an optional Sentry hook
- **Docker Compose** one-command startup for web, API and worker

The data layer defaults to SQLite so the app starts with no secrets. Docker Compose also defaults to SQLite (`DB_BACKEND=sqlite`); set `DB_BACKEND=turso` plus the Turso variables for a hosted database. Supabase is a Postgres connection-string change. See [docs/architecture.md](docs/architecture.md).

## Quickstart

```bash
cd BusFeed
docker compose up --build
```

Open **http://localhost:3000** for the ops workspace. The primary routes are:

- `/` — ops home
- `/routes` — routes, stop sequences and bus scheduling
- `/feedback` and `/feedback/[id]` — rider feedback and call evidence
- `/issues` and `/issues/[id]` — issue queue and resolution
- `/trips`, `/trips/[id]`, `/trips/[id]/log` and `/trips/new` - trip board, trip detail, activity log and scheduling
- `/conductor` — mobile conductor view

The stack starts with seeded data, the active conductor trip and mock calling. No `.env` file and no API keys are needed. Docker Compose runs the web app, API and call worker, and stores SQLite in the `busfeed-data` volume. Docker Desktop with WSL2 is required on Windows.

To use a hosted Turso database instead, add `DB_BACKEND=turso` plus `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN` to your private `.env` before starting Compose. To force local SQLite even when Turso variables exist, set `DB_BACKEND=sqlite`.

### Schedule a bus

1. Open **/routes** and create a route: code, name, origin, destination and the ordered stops with minutes after departure.
2. Open **/trips/new**, pick the route, service date and departure, then enter the bus number and conductor.
3. The trip is created with every route stop scheduled at `departure + offset`. Ops can then add riders to that trip.

### Add a rider and call now

1. Open **/trips** and choose a trip.
2. In **Passenger manifest**, enter the rider’s name and E.164 phone number, an optional seat, the destination stop and the language.
3. Press **Add rider**, or **Add & call now** to create the rider and put the call at the front of the queue. The worker dials on its next poll (3 seconds by default), and the trip's Call coverage panel shows the attempt.

The button disables and explains why when calls are paused, the trip is closed, the rider has opted out, Bolna is not configured, or the rider already has a terminal call. There is still no ops login, so protect the dashboard before entering real numbers; see [VPS deployment](docs/deployment-vps.md).

Calls start live. Pause or resume them from **Call controls** in the sidebar, or through the API:

```bash
curl -X POST http://localhost:3000/backend/call-controls/pause
curl -X POST http://localhost:3000/backend/call-controls/resume
```

The sample manifest uses placeholder numbers (`+9100000001xx`). In mock mode nothing is dialled on the telephone network; switch `WORKER_PROVIDER=bolna` and add real riders before a live call.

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

The test suite covers the API, full Hindi and Marathi simulator conversations, opt-out handling, webhook idempotency, the post-call feedback fallback, the route and trip seed, route creation and bus scheduling, conductor matching/idempotency/kill switch, the worker retry/terminal-state/recovery paths, the live Bolna provider, the agent tools and token gates, live-call webhook finalization, the one-retry policy and the answered-call guard, ops home/feedback/issues/trips APIs, issue resolution rules, alert acknowledgement/resolution, the database backend switch and the Alembic upgrade path.

### Sample data

```bash
cd apps/api
python -m app.seed_clean
```

This creates one route (Pune → Mumbai, nine stops), one trip and a ten-passenger manifest. It is idempotent. To recreate the sample rows:

```bash
python -m app.seed_clean --reset --yes
```

The manifest uses placeholder numbers. In mock mode nothing touches the telephone network; switch to `WORKER_PROVIDER=bolna` and add real riders for a live call.

## Live calling

Do this only on a private deployment, never on a public dashboard.

1. **Named tunnel.** Follow [infra/cloudflared/README.md](infra/cloudflared/README.md). The tunnel routes only `/api/agent/tools/pilot/*` and `/api/webhooks/bolna` to FastAPI; the ops and conductor UI return 404 from the public hostname.
2. **Configuration.** In `.env`, set `API_PUBLIC_URL` to the tunnel origin, generate `AGENT_TOOL_TOKEN` and `BOLNA_WEBHOOK_TOKEN`, and set `BOLNA_API_KEY` and `BOLNA_AGENT_ID`.
3. **Create the agent.** The full agent configuration is versioned at `integrations/bolna/agent/agent.json` and the prompt at `integrations/bolna/agent/prompt.md`:
   ```bash
   python scripts/create_pilot_agent.py
   ```
   The script creates the agent with the four tools, points its webhook at `API_PUBLIC_URL/api/webhooks/bolna`, and writes `BOLNA_AGENT_ID` back to `.env` without printing the full id. After any agent change, run `python scripts/sync_bolna_agent.py check` to catch drift between the repo and the live agent.
4. **Start the live stack.** Set `CALL_MODE=live` and `WORKER_PROVIDER=bolna`, then start the API and worker. `GET /api/integrations/status` should report `live_call_ready: true`.
5. **One call.** Add a real rider to a trip, mark their stop arrived in the conductor view, and wait eight minutes - or press **Call now**. The worker places one Bolna attempt; the agent calls the four tools; the webhook finalizes the transcript. A no-answer gets one retry after ten minutes. A call that already connected is never retried automatically.
6. **Stop immediately** with the **Call controls → Pause calls** action. It cancels scheduled and queued jobs and prevents new dials; it does not hang up a call already in progress.

Open **http://localhost:3000/conductor** for the mobile conductor view.

The worker uses the deterministic mock provider by default. `WORKER_PROVIDER=bolna` switches to the live provider. `MOCK_CALL_OUTCOME=answered|no_answer|failed` selects the mock outcome; `WORKER_POLL_SECONDS` controls the poll interval. A due job becomes one `CallAttempt`. A no-answer gets exactly one retry after 10 minutes. A worker restart requeues a claimed-but-not-started job and fails a job that was already dialing instead of redialling it. A live attempt with a Bolna execution id stays dialing until its terminal webhook; recovery leaves it alone for `WORKER_LIVE_STALE_SECONDS`.

## Environment

Copy `.env.example` to `.env` only when you need to override the defaults. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DB_BACKEND` | `auto` (default), `sqlite`, or `turso`; Docker defaults to `sqlite` |
| `CALL_MODE` | `mock` (default) or `live` |
| `CALL_DELAY_MINUTES` | Minutes between a stop arrival and the first call, default 8; ops can override one job with Call now |
| `DATABASE_URL` | SQLite by default; set a Supabase/Postgres URL for hosted Postgres |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Turso/libSQL for a hosted database; local SQLite remains the default |
| `SEED_SAMPLE_DATA` | Seed the sample route and trip on local SQLite at startup |
| `WORKER_PROVIDER` | `mock` (default) or `bolna` for live calling |
| `MOCK_CALL_OUTCOME` | `answered`, `no_answer`, or `failed` for worker tests |
| `WORKER_POLL_SECONDS` | Worker poll interval, default 3 seconds |
| `WORKER_HEARTBEAT_SECONDS` | Minimum interval between heartbeat writes, default 15 seconds |
| `WORKER_HEARTBEAT_STALE_SECONDS` | Age after which the worker is reported unhealthy |
| `WORKER_LIVE_STALE_SECONDS` | How long recovery leaves a live call with a provider id alone, default 1800 |
| `WEBHOOK_STORE_PAYLOADS` | Store the full terminal webhook gzip-compressed, default true |
| `WEBHOOK_PAYLOAD_STATUSES` | Statuses captured in full, default `completed,no_answer,failed,declined` |
| `WEBHOOK_GZIP_LEVEL` | Compression level for stored payloads, default 6 |
| `WEBHOOK_PAYLOAD_MAX_BYTES` | Skip storage above this raw size, default 10 MB; 0 disables |
| `BOLNA_API_KEY` | Bolna live calling |
| `BOLNA_AGENT_ID` | Agent created from `integrations/bolna/agent/` by `scripts/create_pilot_agent.py` |
| `BOLNA_AGENT_NAME` | Optional human-readable agent name shown in Call controls |
| `SARVAM_API_KEY` | Sarvam speech-to-text key for conductor voice alerts (preferred) |
| `DEEPGRAM_API_KEY` | Deepgram speech-to-text key for the fallback provider |
| `TRANSCRIPTION_PROVIDER` | `auto`, `sarvam` or `deepgram`; defaults to auto |
| `BOLNA_FROM_NUMBER` | Optional Bolna outbound number |
| `BOLNA_WEBHOOK_TOKEN` | Required shared secret for webhooks |
| `BOLNA_HTTP_TIMEOUT_SECONDS` | Bolna API timeout, default 30 seconds |
| `AGENT_TOOL_TOKEN` | Required shared secret for agent tools |
| `API_PUBLIC_URL` | Named-tunnel origin used in the tool and webhook URLs |
| `LOG_LEVEL` | `INFO` by default; `DEBUG`, `WARNING`, `ERROR` or `CRITICAL` |
| `LOG_DIR` | Rotating log directory; Docker `/data/logs`, local `apps/api/logs` |
| `LOG_TO_FILE` | Write the rotating file, default true; stdout is always kept |
| `LOG_JSON` | JSON-lines output for a log shipper, default false |
| `WEB_BIND` | Host address for the web port; use `127.0.0.1` on a VPS |
| `SENTRY_DSN` | Optional; blank keeps telemetry off |

A rider on the manifest is dialled when their stop is marked. An explicit opt-out is respected before every dial.

## Logs and telemetry

The API and worker share `apps/api/app/logging.py`. Logs go to stdout (Docker
captures them) and to size-rotated files in `LOG_DIR`: `api.log` and
`worker.log`, 10 MB × 5 backups each. Request logs carry an `X-Request-ID` and
never include bodies, query strings or phone numbers. Health checks are hidden
at `INFO`. `LOG_JSON=true` switches to JSON lines.

Sentry is **not connected**: `SENTRY_DSN` is blank and no telemetry leaves the
process. The hook is implemented in the same module; add a DSN and restart to
enable error reporting. See [docs/logging.md](docs/logging.md) for locations,
rotation, configuration and verification commands, and
[docs/deployment-vps.md](docs/deployment-vps.md) for the VPS + Cloudflare Tunnel
runbook.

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

- No API key is required for local mock calling.
- `.env` is ignored; only `.env.example` is committed.
- Webhooks are validated with Pydantic and can require a shared-secret header.
- Agent tools can require `X-Agent-Token`.
- An explicit opt-out is terminal; calls are re-checked against it immediately before dialling.
- The ops dashboard has no login yet. Protect it with Cloudflare Access or app auth before putting real passenger data behind it.

## Known gaps

- The live path is implemented and covered by the local suite. A first production call still needs the named tunnel hostname.
- The natural Hinglish/Marathi prompt has not yet passed a live Marathi quality test.
- The ops pages replace the primary navigation, but the old dashboard routes still exist until M7.
- Turso requires the optional `requirements-turso.txt` build; local SQLite is the default and tested path.
- Agent summaries are template-based in mock mode; live Bolna summaries come from the provider payload.
- The prototype does not integrate with a real booking system.
- No app-level authentication, billing or multi-tenant onboarding yet.

## Documentation

- [Architecture](docs/architecture.md)
- [Logging and telemetry](docs/logging.md)
- [VPS deployment with Cloudflare Tunnel](docs/deployment-vps.md)
- [Milestones](docs/planning/milestones.md)
- [Demo use cases](docs/planning/demo-use-cases.md)
- [Agent spec](integrations/bolna/agent/agent.json)
- [Agent prompt](integrations/bolna/agent/prompt.md)
- [Named tunnel setup](infra/cloudflared/README.md)
- [Product demo flow](docs/demo-flow.md) - step-by-step walkthrough and speak track
- [Live call runbook](docs/live-call-runbook.md) - named tunnel, agent creation and pre-flight call
- [Demo deck v1](docs/BusFeed_Demo_Deck_v1.pdf)
- [Demo deck v0](docs/BusFeed_Demo_Deck_v0.pdf)
- [Submission checklist](docs/submission.md)
- [Earlier three-minute demo script](docs/demo-script.md)
- [Demo video](docs/demo/BusFeed_Demo.mp4)
- [Earlier pitch deck outline](docs/pitch-deck.md)
- [Earlier pitch deck PDF](docs/BusFeed_Pitch_Deck.pdf)
