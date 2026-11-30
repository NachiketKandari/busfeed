# BusFeed

**Voice-first operations for Indian bus travel.**

The conductor marks the stop. Every rider bound for it gets a phone call in their
own language, and anything unusual on the road is spoken, not typed. Ops sees the
trip, the call and a written audit trail.

BusFeed is a working prototype of one loop, end to end, built for Build for
Bharat Round 2 in the **public infrastructure and civic services** theme. It
starts with `docker compose up`, needs no `.env` file and no API keys, and seeds
a Pune → Mumbai trip so the flow can be tried immediately.

## The problem

A bus leaves Pune for Mumbai with ten riders and nine stops. The conductor
coordinates who gets off where by shouting, from memory, a paper manifest or a
WhatsApp thread. The rider has no signal that their stop is next. Ops finds out
after the complaint, with no record of which stop was called or what was said.

## The loop

1. **The conductor marks the stop.** One button on the next stop card records the
   arrival. Alerts and exception notes are spoken, not typed.
2. **Calls are queued.** Every rider whose destination is that stop gets a call
   job. A call is scheduled eight minutes after the arrival by default; ops can
   override one job with **Call now**.
3. **The rider answers.** A normal phone call in Hindi, Marathi, Hinglish or
   English. No app, no form, no smartphone required. The agent confirms the
   stop, captures a rating, one issue and an optional callback.
4. **Ops sees it.** The call, transcript, issue and alert land in the ops
   workspace, and every change is written to the trip's activity log.

A no-answer gets exactly one retry after ten minutes. A call that connected is
never retried automatically. An explicit opt-out is checked before every dial
and is terminal.

## What works now

- **Routes** — a route defines the stop sequence and the minutes after
  departure. Every bus scheduled on that route inherits the stops.
- **Trips** — a board and detail page with conductor, bus, stop timeline,
  manifest, masked phone numbers, call jobs and attempts, issues, alerts and
  exceptions. Ops can schedule a bus, add a rider, choose the destination and
  language, and queue a call immediately.
- **Trip controls** — change the trip status with a required note, or undo the
  latest stop the conductor marked. Undo keeps any call that already connected,
  cancels the queued calls for that stop and requeues only the riders who were
  not reached.
- **Trip activity log** — every status change, arrival, undo, rider edit, call
  queue, exception and alert acknowledgement is stored in `audit_events` and
  shown on a filterable per-trip page at `/trips/[id]/log`.
- **Conductor view** — a phone-sized screen with the next stop, the stop list,
  alerts and exception notes. The message recorder defaults to **Speak** with a
  **Type** tab always available.
- **Voice transcription** — Sarvam `saaras:v4` with automatic Indian-language
  detection is preferred; Deepgram `nova-3` with `language=hi` is the fallback.
  One clip, 30 seconds maximum. The audio is sent to the provider and discarded;
  only the transcript is stored.
- **Call worker** — a separate process polls due jobs, places a mock or live
  Bolna attempt, retries a no-answer once, and exposes a heartbeat. The kill
  switch cancels scheduled and queued work.
- **Feedback, issues and alerts** — filterable queues, call evidence with the
  rider's own words, and issue resolution that requires an owner and an action
  note. When the end-of-call webhook carries a recording link, the call page
  plays the recording next to the transcript. The audio stays with the provider;
  BusFeed stores the link, not the file.
- **Zero-key start** — SQLite and the mock call provider are the defaults in
  Docker Compose. No secret is required to reach any screen.

## Stack

- **Next.js** web app: ops desktop and conductor mobile in one responsive app
- **FastAPI** API, agent tools, webhook and business logic
- **Worker** process for durable call jobs, retries and the live provider
- **SQLAlchemy** data layer with Alembic migrations
- **SQLite** for the zero-key local and Docker demo
- **Turso / libSQL** optional hosted SQLite
- **PostgreSQL** optional through `DATABASE_URL`
- **Bolna** outbound calling and multilingual voice orchestration
- **Sarvam** and **Deepgram** speech-to-text
- **Docker Compose** one-command startup for web, API and worker

## Quickstart

```bash
docker compose up --build
```

Open **http://localhost:3000**.

No `.env` file and no API keys are needed. Compose defaults to SQLite in a named
volume, seeds the sample route and trip, and runs the worker in mock mode.
Docker Desktop with WSL2 is required on Windows.

Primary routes:

- `/` — operations home
- `/routes` — routes, stop sequences and bus scheduling
- `/trips`, `/trips/new`, `/trips/[id]`, `/trips/[id]/log` — trip board,
  scheduling, detail and activity log
- `/feedback`, `/issues` — rider feedback and the issue queue
- `/conductor` — the conductor's phone view
- `/settings` — call controls, worker health and integration status

The browser only talks to Next.js; `/backend/*` is proxied to FastAPI inside the
Compose network.

### Walk the loop

1. Open `/conductor`. The seeded Deccan Voyager trip shows **Talegaon** as the
   next stop with one rider destined there.
2. Tap **Add alert**, leave the tab on **Speak**, and say something like
   *"AC theek se kaam nahi kar rahi"*. The transcript fills the message.
3. Mark **Talegaon** reached. The trip page shows a queued call for that rider.
4. The worker dials within a few seconds in mock mode. Open the call to see the
   transcript, then check `/trips/[id]/log` for the audit entries.

Mock calls never touch the telephone network. The sample manifest uses
placeholder numbers in the `+9100000000xx` and `+9100000001xx` ranges.

### Schedule a bus

1. Open `/routes` and create a route: code, name, origin, destination and the
   ordered stops with minutes after departure.
2. Open `/trips/new`, pick the route, service date and departure, then enter the
   bus number and conductor.
3. The trip is created with every route stop scheduled at `departure + offset`.
   Add riders from the trip page.

## Voice alerts

The recorder posts one audio clip to `POST /api/conductor/transcribe` and shows
the transcript, the detected language and the confidence. The conductor can
re-record, edit the text, or switch to typing at any point.

With no STT key configured, the endpoint returns a normal error and the UI says
voice is unavailable and to type instead. It does not crash and no screen is
blocked.

Keys stay server-side. Audio is not written to disk.

## Live calling

Live calls are optional and need a public webhook. Do this only on a private
deployment, never on a public dashboard.

1. **Named tunnel.** Follow [infra/cloudflared/README.md](infra/cloudflared/README.md).
   The tunnel routes only the agent tools and the Bolna webhook to FastAPI; the
   ops and conductor UI stay off the public hostname.
2. **Configuration.** Set `API_PUBLIC_URL`, generate `AGENT_TOOL_TOKEN` and
   `BOLNA_WEBHOOK_TOKEN`, and set `BOLNA_API_KEY` and `BOLNA_AGENT_ID`.
3. **Create the agent.** The agent spec is versioned in
   [`integrations/bolna/agent/`](integrations/bolna/agent/):
   ```bash
   python scripts/create_pilot_agent.py
   ```
4. **Start the live stack.** Set `CALL_MODE=live` and `WORKER_PROVIDER=bolna`.
   `GET /api/integrations/status` should report `live_call_ready: true`.
5. **One call.** Add a real rider, mark their stop reached, and press **Call
   now**. The agent calls four token-protected tools; the webhook finalizes the
   attempt and transcript.
6. **Stop immediately** with **Call controls → Pause calls**. It cancels
   scheduled and queued jobs and prevents new dials; it does not hang up a call
   already in progress.

## Environment

Copy `.env.example` to `.env` only when you need to override a default. Do not
commit `.env`.

| Variable | Purpose |
| --- | --- |
| `DB_BACKEND` | `auto` (default), `sqlite`, or `turso`; Docker defaults to `sqlite` |
| `CALL_MODE` | `mock` (default) or `live` |
| `CALL_DELAY_MINUTES` | Minutes between a stop arrival and the first call, default 8 |
| `CALL_BUDGET_INR` | Optional self-imposed cap; the live wallet is shown when reachable |
| `CALL_MAX_SECONDS` | Per-call hard cap, default 300; keep in step with the agent |
| `USD_INR_RATE` | Rate used to show Bolna's USD wallet and cost in rupees, default 92 |
| `DATABASE_URL` | SQLite by default; set a PostgreSQL URL for a hosted database |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Turso/libSQL for a hosted database |
| `SEED_LEGACY_DATA` | Seed the legacy tables on local SQLite |
| `SEED_SAMPLE_DATA` | Seed the sample route and trip on local SQLite |
| `WORKER_PROVIDER` | `mock` (default) or `bolna` for live calling |
| `MOCK_CALL_OUTCOME` | `answered`, `no_answer` or `failed` |
| `WORKER_POLL_SECONDS` | Worker poll interval, default 3 seconds |
| `BOLNA_API_KEY` / `BOLNA_AGENT_ID` | Bolna live calling |
| `BOLNA_FROM_NUMBER` | Optional Bolna outbound number |
| `BOLNA_WEBHOOK_TOKEN` | Shared secret required by the webhook |
| `AGENT_TOOL_TOKEN` | Shared secret required by the agent tools |
| `API_PUBLIC_URL` | Public origin used in the tool and webhook URLs |
| `TRANSCRIPTION_PROVIDER` | `auto`, `sarvam` or `deepgram`; defaults to auto |
| `SARVAM_API_KEY` / `SARVAM_STT_MODEL` | Sarvam speech-to-text (preferred) |
| `DEEPGRAM_API_KEY` / `DEEPGRAM_STT_LANGUAGE` | Deepgram fallback (Hindi) |
| `WEB_BIND` | Host address for port 3000; use `127.0.0.1` behind a tunnel |
| `SENTRY_DSN` | Optional; blank keeps telemetry off |

## Tests

```bash
cd apps/api
python -m pytest
```

The suite covers the API, Hindi and Marathi simulator conversations, opt-out
handling, webhook idempotency, the post-call fallback, route and trip seeding,
conductor matching and idempotency, the worker retry and recovery paths, the
live Bolna provider, agent tool token gates, live-call finalization, ops
feedback and issue APIs, alert acknowledgement, undo semantics, transaction
rollback, transcription parsing and provider fallback, the database backend
switch and the Alembic upgrade path.

## Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js app: ops desktop + conductor mobile
│   └── api/                    # FastAPI service, worker, migrations and tests
├── integrations/bolna/         # versioned agent spec, prompt and tool contract
├── infra/cloudflared/          # named-tunnel config example and setup
├── docs/
│   ├── architecture.md         # system design and data model
│   ├── build-for-bharat/       # Round 2 plan, demo script, deck and checklist
│   └── deployment-vps.md       # VPS + Cloudflare Tunnel runbook
├── docker-compose.yml
├── .env.example
└── README.md
```

## Credentials and privacy

- No API key is required for the local prototype.
- `.env` is ignored; only `.env.example` is committed.
- Webhooks are validated with Pydantic and can require a shared-secret header.
- Agent tools can require `X-Agent-Token`.
- An explicit opt-out is terminal and re-checked immediately before dialling.
- Phone numbers are masked in the UI.
- Recorded audio is sent to the STT provider and discarded; only the transcript
  is stored. Call recordings stay on the telephony provider; BusFeed stores the
  link the provider returns and the link expires on the provider's schedule.
- The ops dashboard has no login yet. Protect it with Cloudflare Access or app
  auth before putting real passenger data behind it.

## Known gaps

- The live Bolna path is implemented and covered by the local suite; the first
  production call still needs a named tunnel hostname and a verified number.
- The outbound conversation quality has not been evaluated at scale in Marathi.
- There is no booking-system integration; riders are added to a manifest.
- No app-level authentication, billing or multi-tenant onboarding.
- Legacy API routers for journeys, passengers, campaigns and the simulator still
  exist for compatibility, but they are not part of the product UI.

## Documentation

- [Architecture](docs/architecture.md)
- [Build for Bharat plan](docs/build-for-bharat/PLAN.md)
- [Demo script](docs/build-for-bharat/DEMO_SCRIPT.md)
- [Pitch deck copy](docs/build-for-bharat/DECK.md)
- [Submission checklist](docs/build-for-bharat/CHECKLIST.md)
- [Logging and telemetry](docs/logging.md)
- [VPS deployment with Cloudflare Tunnel](docs/deployment-vps.md)
- [Live call runbook](docs/live-call-runbook.md)
- [Agent spec](integrations/bolna/agent/agent.json)
