# BusFeed — clean subset architecture v0.1

> Draft for review. This is the implementation plan for the clean subset only. No schema or code changes yet.

## 1. Scope

One responsive web app with two experiences:

- **Ops lead:** desktop home, feedback, issues, trips. Trip detail includes conductor, bus and rider information for call follow-up.
- **Conductor:** mobile trip, stop arrival, exceptions and conductor-created alerts.

One active seeded pilot trip with stops and a manifest. Live calls only to 1–3 privately allowlisted testers. A real worker schedules calls after stop arrival. Bolna is the live voice provider. Local SQLite is used for tests and the zero-key demo; Turso/libSQL hosts the private pilot database. `DB_BACKEND` selects the backend explicitly: Docker defaults to `sqlite`, while the hosted pilot sets `turso`. The local ops demo can add one completed historical trip with synthetic feedback, issues and alerts; it never runs on Turso.

**Stack decision:** keep FastAPI + Next.js + Docker + Bolna. Local SQLite remains the test/demo path; the hosted private pilot uses Turso/libSQL. The database switch was made after the M1 baseline, so the same Alembic schema and seed run against both.

## 2. Components

| Component | Responsibility |
|---|---|
| Next.js web app | Ops desktop pages, conductor mobile pages, lab/settings. Same app, responsive routes. |
| FastAPI API | Reads, conductor actions, feedback/issue workflow, agent tools, webhook. |
| Worker process | Polls `call_jobs`, waits 8 minutes, places calls, schedules one retry after 10 minutes. |
| SQLite / Turso | Local SQLite for tests and the zero-key demo; Turso/libSQL for the hosted private pilot. Same schema and migrations. |
| Bolna agent | Live voice call. Fetches trip context, records feedback/issues, flags mismatch/safety. |
| Named Cloudflare Tunnel | Exposes only `/backend/agent/tools/*` and `/backend/webhooks/bolna` to Bolna. The operator/conductor UI stays private. |

No public dashboard. No auth system in this slice. Role separation is route-based only, not a security boundary.

## 3. Data model

### Keep

- `Passenger`: name, phone, language, synthetic/live-tester flag.
- `Call`: one provider attempt, linked to a journey, stop and passenger.
- `CallTurn`: transcript.
- `AgentEvent`: tool/audit events, with source and error fields.
- `WebhookEvent`: idempotency and raw event status.

### Reshape

- `Journey` becomes the trip: route, service, bus, conductor, scheduled/actual times, status. `completed_at` becomes nullable.
- `Feedback` becomes: overall rating, free-text note, stop confirmed, reported stop, late-night safety answer, callback requested, source.
- `Complaint` becomes `Issue`: category, severity, description, owner, status, resolution note, source call.

### Add

- `TripStop`: journey, name, sequence, scheduled arrival, actual arrival, status.
- `ManifestPassenger`: journey, passenger, seat, destination stop, language, live-tester flag.
- `StopEvent`: arrival, conductor, exception type, note, timestamp.
- `CallJob`: journey, stop, manifest passenger, due time, attempt, status, last error, next retry.
- `Alert`: type (`stop_mismatch`, `safety`), severity, call, passenger, journey, stop, message, status, acknowledged by/at.

### Remove from the clean subset

- Seven fixed rating columns.
- `Question` and the question editor.
- Campaign policy fields until a real engine exists.
- `provider_data` duplication.
- Fake tool latencies and fabricated events.
- Public recording URLs.

### Minimum constraints

- Unique live-test allowlist entry per phone.
- Unique `(journey_id, manifest_passenger_id, stop_id)` for a call job.
- One `Call` per job attempt.
- Unique `(call_id, sequence)` for transcript turns.
- `Issue.resolution_note` required when status is `resolved`.
- Terminal call states cannot regress.

## 4. State machines

### Journey

`scheduled → in_progress → completed | cancelled`

Conductor arrival moves the trip to `in_progress`; the last stop or an explicit end moves it to `completed`.

### TripStop

`pending → arrived → departed`

For the clean subset, marking arrival is the trigger. Departure can be implicit when the next stop is marked.

### CallJob

`scheduled → queued → dialing → completed | no_answer | failed | cancelled`

- On stop arrival: create jobs with `due_at = arrival + 8 minutes`.
- Worker picks up due jobs, creates a `Call`, dials Bolna.
- No answer: set `no_answer` and schedule one retry at +10 minutes.
- Retry fails: `failed`, visible in the trip and feedback history.
- Kill switch cancels all `scheduled` jobs immediately.

### Call

`queued → ringing → in_progress → completed | no_answer | failed | declined`

Late webhook events cannot move a terminal call backwards. `call-disconnected` is terminal, not `in_progress`.

### Issue

`open → in_review → resolved`

Resolution requires an owner and an action note. Reopening clears the resolution timestamp but keeps the note history (or appends a new note in the minimal version).

### Alert

`open → acknowledged → resolved`

A stop mismatch and a safety concern are separate alert types. If the passenger says they are still on the bus, severity is `urgent`.

## 5. API surface

### Ops

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/ops/home` | Urgent alerts, attention queue, today’s trips, recent feedback |
| GET | `/api/feedback` | Paginated/filterable feedback list |
| GET | `/api/feedback/{call_id}` | Transcript, feedback, issue, stop and alert context |
| GET | `/api/issues` | Filterable issue queue |
| GET | `/api/issues/{id}` | Issue evidence and resolution state |
| PATCH | `/api/issues/{id}` | Owner, status, action note |
| GET | `/api/trips` | Trip list with progress and coverage |
| GET | `/api/trips/{id}` | Stops, manifest, calls, issues, alerts |
| POST | `/api/alerts/{id}/acknowledge` | Conductor/ops acknowledgement |
| POST | `/api/alerts/{id}/resolve` | Close after action |

### Conductor

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/conductor/trips/{id}` | Current trip, stops, manifest counts, alerts |
| POST | `/api/conductor/trips/{id}/stops/{stop_id}/arrive` | Mark arrival and create call jobs |
| POST | `/api/conductor/trips/{id}/stops/{stop_id}/exceptions` | Four exception types and note |
| POST | `/api/conductor/trips/{id}/alerts` | Conductor-created safety/operational/passenger alert |
| POST | `/api/conductor/alerts/{id}/acknowledge` | Acknowledge a mismatch/safety alert |

### Agent tools

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/agent/tools/trip-context` | Passenger, journey, stop, language, late-night flag, safety prompt |
| POST | `/api/agent/tools/record-feedback` | Overall rating, note, stop confirmation, safety answer, callback |
| POST | `/api/agent/tools/flag-stop-mismatch` | Reported stop, still-onboard flag |
| POST | `/api/agent/tools/flag-safety` | Safety answer and detail |

All agent tools require a shared token. No open-token fallback. The webhook requires its token; no open fallback.

### Lab / health

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness, database, worker heartbeat |
| GET | `/api/integrations/status` | Bolna/agent/webhook/tunnel health |
| POST | `/api/lab/simulate` | Run the deterministic simulator |
| POST | `/api/lab/live-call` | One allowlisted live test call |
| POST | `/api/lab/reset` | Private local reset |
| GET | `/api/call-jobs` | Masked call-job and attempt state |
| POST | `/api/call-jobs/{id}/cancel` | Cancel a scheduled/queued job |

### Remove

- `POST /api/calls/live` from the public proxy.
- `PATCH /api/campaign`, `PUT /api/questions`.
- Public demo reset/backfill.
- `GET /api/journeys`/`passengers` as top-level product APIs; they become trip context.
- `lookup_faq` and its endpoint (not core to this product).

## 6. Bolna agent contract

The agent must not be a survey. It should:

1. Fetch trip context with the call ID.
2. Confirm the passenger and stop.
3. If the stop is wrong, ask where they got off and whether they are still on the bus.
4. Ask overall rating.
5. Ask what went well or what went wrong.
6. Capture one issue with category, severity and optional callback.
7. Between 21:00 and 07:00, ask the safety question.
8. Save feedback and flags before the call ends.
9. If it misses a tool, the webhook fallback can recover only from explicit transcript evidence and must mark the source as `fallback`, not pretend a tool ran.

No FAQ, no payment, no identity collection, no recording claim.

## 7. Scheduling and reliability

- One `worker` process, one poll loop, database-backed jobs.
- Jobs survive restarts; due times are absolute.
- One retry only, at +10 minutes.
- Due jobs are claimed with a conditional `UPDATE ... RETURNING`; a second worker cannot claim the same row.
- A call attempt is committed locally before the provider request. M3's mock provider never dials. M5 adds provider-execution reconciliation for the live path.
- A crash after the attempt commit is recovered conservatively: a claimed-but-not-started job is requeued, while a job already marked dialing is failed rather than redialled.
- Webhook handling is atomic: state update + idempotency record in one transaction.
- Unmatched webhooks are stored and retried/reconciled, not silently swallowed.
- Terminal states are guarded.
- Worker heartbeat is written every cycle and is visible in health/integrations and Docker health.
- Kill switch cancels `scheduled` and `queued` jobs and prevents new dials; it does not hang up an active call.
- The Turso HTTP driver wraps each connection in explicit `BEGIN`/`COMMIT`/`ROLLBACK`. A webhook or job claim must use one session and one transaction; do not split an atomic write across requests.

## 8. Access and exposure

- UI: private only.
- Agent tools and webhook: public but token-protected, path-limited through the named tunnel.
- No auth in the clean subset; do not expose the dashboard or conductor pages publicly without a tunnel-level access policy or a private network.
- Live testers: 1–3 allowlisted numbers, no synthetic dialling, no public number entry.
- No recording playback.
- `.env` remains local and gitignored; no secrets in docs or screenshots.
- The hosted database uses a database-scoped Turso token. Platform/group tokens are used only for setup and are never stored in the repo.

## 9. What to keep from the current app

- FastAPI + Next.js + SQLite/Turso + Docker.
- The call/transcript/agent-event foundation.
- The design system’s palette and primitives.
- The simulator as a lab tool.
- The existing webhook idempotency concept and token checks.
- The Docker zero-key demo path for local development.

## 10. What to remove or replace

- Campaign/question settings.
- Public live-call form.
- Public reset/backfill.
- Hardcoded shell status and user/company identity.
- Seven-rating feedback model.
- Complaint one-per-call model.
- Fabricated tool events/latencies.
- Recording player.
- Multi-vertical/billing copy.
- Old journeys/passengers pages as primary destinations.

## 11. Build sequence

1. New schema and synthetic trip/stop/manifest seed, including labelled live testers.
2. Domain services: arrival → matching → call jobs; feedback/issue/alert writes.
3. Worker + kill switch + retry/reconciliation.
4. Conductor mobile flow.
5. Ops home, feedback, issues, trips.
6. Bolna prompt/tools/webhook for the new contract.
7. Named tunnel and live test.
8. Remove obsolete surfaces.
9. Tests for the full live path, retry, mismatch, safety and resolution.

## 12. Test plan

- Arrival matches only passengers whose destination is that stop.
- Only allowlisted testers create live calls.
- 8-minute delay and one 10-minute retry.
- No duplicate call for the same stop/passenger.
- Kill switch cancels pending jobs.
- No-answer and failure states are visible.
- Stop mismatch creates an alert and an urgent still-onboard variant.
- Late-night safety answer creates/does not create the right alert.
- Issue resolve requires owner + note.
- Terminal call status cannot regress.
- Duplicate webhook is a no-op; out-of-order events do not corrupt state.
- Agent tools reject missing/invalid tokens.

## 13. Remaining external setup

- Named Cloudflare hostname.
- 1–3 testers and their stops.
- Marathi live quality call.
- Ops on-call number for safety escalation.
- Pilot duration.
