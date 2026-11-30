# BusFeed — architecture

> Working prototype for the Wispr × Scaler Round 2 build. The mock path is fully demoable without keys. The live Bolna agent is created and verified through the remote MCP, and a real test call connected successfully. The first live call missed its final save-tool call, so a webhook/backfill fallback and a hardened prompt were added.

## 1. Product thesis

Bus operators finish thousands of journeys every day but hear from only a small, self-selected group of passengers. Forms and app notifications arrive too late and are easy to ignore. BusFeed closes the loop with a short, proactive voice conversation after the journey and turns the result into structured, actionable feedback.

The first market is intercity bus operators in India. The prototype uses one fictional operator, **Sahyadri Roadways**, and sample passengers and trips. Other verticals are a later expansion, not a Round 2 feature.

## 2. Prototype scope

Included:

- Overview with call, answer, completion, rating and complaint metrics.
- Journey and passenger browsing with opt-out state.
- One post-journey campaign with calling window, retries, daily cap, languages and question set.
- A working multilingual simulator that writes a real call, transcript, feedback and complaint into the database.
- Call detail with transcript, ratings, summary, complaint and agent tool trace.
- FastAPI agent tools: journey context, FAQ, feedback capture, complaint escalation.
- Bolna webhook processing with schema validation, optional shared-secret auth and idempotency.
- Live Bolna adapter behind environment flags, with safe “not configured” states.
- Docker Compose startup with no external credentials.

Deliberately excluded:

- Authentication and role management.
- Billing, subscriptions and multi-tenant onboarding.
- Real booking-system integrations.
- Real SMS, WhatsApp or email follow-up.
- Generic industry templates or a no-code campaign builder.
- Production recording retention.

## 3. Demo story

1. The operator opens the overview and sees 22 completed calls, a 64% answer rate and open complaints.
2. They open a completed Pune → Mumbai journey and start a simulated call.
3. Priya introduces herself as an AI assistant, starts in natural Hinglish and follows the passenger’s language and code-switching.
4. The passenger rates the journey, reports a delay and asks about refunds.
5. Priya follows up, offers a support callback and confirms the summary.
6. The call record appears with ratings, complaint, transcript and agent tool trace.

The same persistence path is used by a real Bolna webhook.

## 4. System architecture

```text
┌──────────────────────────────┐
│ Next.js admin + simulator    │  public :3000
│ App Router + TypeScript      │
└──────────────┬───────────────┘
               │ /backend/* proxy
┌──────────────▼───────────────┐
│ FastAPI                      │  internal :8000
│ dashboard · simulator · tools│
│ Bolna adapter · webhook      │
└──────────────┬───────────────┘
               │ SQLAlchemy
┌──────────────▼───────────────┐
│ SQLite (demo / Docker)       │  /data volume
│ Turso (optional hosted)      │
│ Supabase Postgres (optional) │
└──────────────────────────────┘
```

Only port 3000 is published by Docker Compose. The API stays on the internal network. Next.js proxies `/backend/*` to FastAPI, so the browser uses one origin and no CORS configuration is required.

The webhook and agent-tool URLs are also exposed through that proxy:

- `POST /backend/webhooks/bolna`
- `POST /backend/agent/tools/journey-context`
- `POST /backend/agent/tools/faq`
- `POST /backend/agent/tools/record-feedback`
- `POST /backend/agent/tools/flag-complaint`

## 5. Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js dashboard and simulator
│   └── api/                    # FastAPI app, tests, seed data
├── integrations/bolna/         # versioned agent spec, prompt and tool contract
├── docs/
├── docker-compose.yml
├── .env.example
└── README.md
```

## 6. Data model

| Entity | Purpose |
| --- | --- |
| `companies` | Operator profile and support details. |
| `passengers` | Name, phone, preferred language and opt-out state. |
| `journeys` | Legacy per-passenger journey row (prototype schema). |
| `routes` | Route code, name, origin, destination and service label. |
| `route_stops` | Ordered stop template for a route, as minutes after departure. |
| `trips` | One dated bus run on a route: bus number, conductor, departure and status. |
| `trip_stops` | Instantiated stop times for a trip (`departure + offset`). |
| `manifest_passengers` | The riders on a trip: seat, destination stop and language. |
| `call_jobs` | Durable queue row per rider call: status, due time, attempts and last error. |
| `call_attempts` | One provider dial per attempt with status, duration, cost and summary. |
| `campaigns` | Status, calling window, retry policy, languages and daily cap. |
| `questions` | Ordered question set with English, Hindi and Marathi labels. |
| `calls` | Legacy prototype call record. |
| `call_turns` | Ordered transcript turns with speaker and language. |
| `feedback` | Overall rating, note, recommendation and suggestion. |
| `issues` | Categorised issue with severity, owner, resolution and evidence. |
| `alerts` | Stop mismatch and safety alerts linked to a trip, stop and attempt. |
| `agent_events` | Tool name, request, response and latency. |
| `webhook_events` | Provider event ID and processed state for idempotency. |
| `audit_events` | Append-only trip activity: status changes, stop arrivals and undos, rider edits and call queues. |

All IDs are readable strings such as `trp_demo_001` so data is easy to inspect.
A route has many trips; every trip has its own manifest. Call jobs are unique per
`(trip, stop, manifest passenger)`.

## 7. Voice flow

Opening:

> “Hi, this is Priya, an AI assistant calling on behalf of Sahyadri Roadways. Thank you for travelling with us. Could I take two minutes to understand your experience?”

Flow:

1. Retrieve journey and passenger context.
2. Ask for an overall rating from 1–5.
3. Capture cleanliness, safety, punctuality, bus condition, stops and driver/conductor behaviour.
4. Follow up on low ratings or complaints; offer a callback.
5. Answer company questions from the FAQ tool.
6. Summarise the feedback, confirm it and end.
7. Persist structured feedback and the transcript.

Passengers can decline, skip a question or end at any point. An opt-out is stored immediately.

Language handling:

- English, natural Hinglish and code-switched Marathi.
- Start in the passenger’s preferred language.
- Accept mid-sentence code-switching.
- Avoid Sanskritised Hindi and literary Marathi; use the words passengers actually use for bus, seat, stop, delay, refund and support.
- Ask for repetition or confirmation instead of guessing.
- Skip after repeated failure rather than looping.
- Aim for a two-minute happy path.

## 8. Mock mode

The simulator is the judge path:

- Deterministic state machine.
- Quick replies and free text.
- Optional browser speech synthesis and speech recognition.
- Same database, API and post-call path as live calls.
- Clearly labelled “Simulated call”.
- Writes a representative call duration even when quick replies compress the interaction.

The simulator is not presented as a Bolna call. This is intentional.

## 9. Live Bolna path

Required environment:

```text
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...
BOLNA_AGENT_NAME=...            # optional human-readable name shown in Call controls
BOLNA_WEBHOOK_TOKEN=...
AGENT_TOOL_TOKEN=...
API_PUBLIC_URL=https://your-host.example   # web origin, not API port

# Conductor voice alerts (Sarvam preferred, Deepgram fallback)
TRANSCRIPTION_PROVIDER=auto
SARVAM_API_KEY=...
DEEPGRAM_API_KEY=...
```

The FastAPI adapter calls `POST https://api.bolna.ai/call` with the agent ID, E.164 recipient, journey metadata and `call_id`.

Live calls enforce:

- opt-out status;
- completed journey;
- an explicit real test number;
- no seeded demo numbers;
- clear “Bolna not configured” errors.

The webhook handler:

- validates JSON with Pydantic;
- compares the shared-secret header in constant time;
- stores an idempotency key per execution/status;
- ignores interim `in-progress` events for finalisation;
- finalises on `completed`;
- parses transcript and extracted feedback;
- stores recording URL and cost when supplied.

### Bolna MCP

The Bolna MCP server is remote at `https://mcp.bolna.ai/api/mcp` and requires a Bolna API key. It has been configured globally in OpenCode and used to create and verify the BusFeed Hindi agent. Use it to:

1. Create or update the BusFeed agent.
2. Attach the tool URLs and webhook URL.
3. Read back the agent config and verify it.
4. Place one test call to a real number.
5. Compare the execution transcript with the dashboard record.

The UI reports live calling as ready when the key, agent ID, public URL and webhook token are present. Opt-out is re-checked immediately before every dial.

The agent is configuration-as-code. `integrations/bolna/agent/agent.json`
holds the full agent configuration and `prompt.md` holds the system prompt; both
are committed and rendered with deployment values from `.env`.
`scripts/sync_bolna_agent.py check` compares the live agent with the repo,
`export` captures a live edit, and `apply` pushes the fields the MCP
`update_agent` tool supports. The HTTP tool contract lives in
`integrations/bolna/tools.md`.

## 10. API surface

Dashboard:

```text
GET  /api/health
GET  /api/overview
GET  /api/journeys
GET  /api/journeys/{journey_id}
GET  /api/passengers
GET  /api/passengers/{passenger_id}
GET  /api/calls
GET  /api/calls/{call_id}
PATCH /api/complaints/{complaint_id}
GET  /api/campaign
PATCH /api/campaign
GET  /api/questions
PUT  /api/questions
GET  /api/integrations/status
```

The legacy calls/journeys/passengers/simulator API routes remain during the backend
cleanup, but the web app no longer ships screens for them. The trip-centric UI reads
the `/api/ops/*`, `/api/feedback`, `/api/issues`, `/api/trips` and `/api/conductor`
surfaces.

Calls and simulator:

```text
POST /api/calls/live
POST /api/simulator/sessions
POST /api/simulator/sessions/{call_id}/turns
POST /api/simulator/sessions/{call_id}/end
```

Call jobs, routes and the manifest:

```text
GET  /api/call-jobs
POST /api/call-jobs/{job_id}/cancel
POST /api/call-jobs/{job_id}/reschedule-now
GET  /api/routes
GET  /api/routes/{route_id}
POST /api/routes
POST /api/trips
PATCH /api/trips/{trip_id}/status
POST /api/trips/{trip_id}/stops/{stop_id}/undo-arrival
GET  /api/trips/{trip_id}/audit
POST /api/trips/{trip_id}/manifest
POST /api/trips/{trip_id}/manifest/{manifest_id}/call-now
POST /api/call-controls/pause
POST /api/call-controls/resume
```

Conductor:

```text
POST /api/conductor/trips/{trip_id}/stops/{stop_id}/arrive
POST /api/conductor/trips/{trip_id}/stops/{stop_id}/undo-arrival
POST /api/conductor/trips/{trip_id}/stops/{stop_id}/exceptions
POST /api/conductor/trips/{trip_id}/alerts
POST /api/conductor/alerts/{alert_id}/acknowledge
POST /api/conductor/transcribe
```

`/transcribe` accepts one short audio clip (30 seconds maximum) and returns
the transcript, detected language and confidence. Sarvam is preferred for
Indian-language auto-detection; Deepgram is the fallback. The audio is sent to
the provider and discarded; only the transcript is stored as the alert message.

`POST /routes` stores a route and its ordered stop templates as offsets from
departure. `POST /trips` schedules one bus on a route for a date and departure
and instantiates the route stops as `trip_stops` at `departure + offset`.

`POST /manifest` creates or reuses a passenger, attaches them to the trip with a
destination stop and seat. No separate per-rider flag is stored; the booking is
the authorization. The conductor's arrival queues a job for every rider destined
for that stop, and the worker re-checks opt-out immediately before dialling. `POST /call-now` creates a
`CallJob` due immediately (or pulls a scheduled job forward) so the next worker
poll places the outbound attempt. The endpoints return a conflict with a
readable reason when calls are paused, the trip is closed, the rider opted out,
Bolna is not configured, or the rider already has a terminal call.

Ops can change a trip's status with `PATCH /trips/{trip_id}/status`.
Cancelling a trip cancels its scheduled and queued call jobs. Only the most
recently marked stop can be undone (`POST .../undo-arrival`); it restores the
previous stop, cancels that stop's queued jobs and refuses once a call has
started. Every status change, arrival, undo, rider edit, call queue, exception
and alert acknowledgement writes one `audit_events` row. `GET
/trips/{trip_id}/audit` powers the per-trip `/trips/{id}/log` page, which
filters by action and free text.

`reschedule-now` sets `due_at` to the current time so the worker's normal claim
path dials on its next poll. It refuses a job that is already queued, dialing or
terminal, and refuses while calls are paused.

Agent tools and webhook as listed above.

## 11. Security and opt-out

- Sample data only in local development.
- Opt-out is enforced by the API.
- Calling window, attempt cap and daily cap are configuration values.
- The agent discloses that it is an AI assistant.
- Webhook token + Pydantic validation + idempotency.
- Agent tools can require a shared token.
- `.env` is excluded from Git.
- No admin auth in the prototype because it contains only mock data. Add auth before real passenger data.

## 12. Deployment and startup

Docker Compose runs two services:

- `api` — FastAPI, SQLite at `/data/busfeed.db`, healthcheck.
- `web` — Next.js standalone build on port 3000, waits for the API healthcheck.

No `.env` is needed. Optional integrations are blank by default.

```bash
docker compose up --build
# http://localhost:3000
```

Tests and CI:

- `python -m pytest` covers the API, simulator, opt-out and webhook.
- GitHub Actions builds both apps and runs a Docker Compose smoke test.
- The compose smoke test is the cross-machine verification path.

### Logging and observability

`apps/api/app/logging.py` configures the API, worker and seed CLI. Logs go to
stdout and to size-rotated files (`api.log`, `worker.log`) under `LOG_DIR`,
with an optional JSON-lines format and a request-id correlation header. Docker's
`json-file` driver is capped at 10 MB × 5 files per container. Sentry is wired
but dormant until `SENTRY_DSN` is set. See [logging.md](logging.md) and the
[VPS deployment guide](deployment-vps.md).

## 13. Known gaps and next steps

- Live Bolna agent is created and verified; a real call connected with transcript and webhook validation.
- The first live agent run missed its final `record_feedback` tool call before hangup. A fallback now derives ratings/complaints from Bolna's summary and transcript; the prompt asks for feedback earlier.
- Turso support requires the optional `requirements-turso.txt` build.
- No real booking-system integration yet.
- No admin authentication yet.
- No app-level SMS/WhatsApp handoff.
- Live link is not deployed yet.
- The hackathon brief names Supabase; the build supports Supabase Postgres through `DATABASE_URL`, but the zero-key demo defaults to SQLite.

## 14. Future verticals

The campaign engine, question sets, voice tools and feedback schema are separable. The next verticals are hotels, restaurants, theatres and employee feedback. The bus-specific journey context remains a template, not a hard-coded assumption in the voice layer.
