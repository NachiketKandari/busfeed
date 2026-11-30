# BusFeed — build log

## 2026-11-28 — M0 and M1

Scope: baseline, backup, Alembic, clean-subset schema and seed. No conductor or ops UI yet.

### Baseline (before changes)

- Current tests: 8 passed.
- Current web production build: passed.
- SQLite database backed up to `backups/busfeed-20261128-153006.db` (286,720 bytes).
- Docker daemon was not running at baseline. It was started after M1 and the Docker smoke passed.
- Existing database had 46 calls and the legacy seven-rating demo data.

### M0 — migrations

- Added `alembic` to `apps/api/requirements.txt`.
- `0001_baseline` captures the pre-Alembic schema.
- Startup now runs versioned migrations instead of `Base.metadata.create_all`.
- Existing pre-Alembic databases are stamped at `0001_baseline` before upgrading.
- Added the SQLAlchemy naming convention for stable constraint/index names.
- SQLite local connections use WAL, `synchronous=NORMAL`, foreign keys and a 5s busy timeout.
- Tests force local SQLite even when `.env` has a hosted database configured.

### M1 — clean schema

New tables: `trips`, `trip_stops`, `manifest_passengers`, `stop_events`, `call_jobs`,
`call_attempts`, `call_attempt_turns`, `call_feedback`, `issues`, `issue_notes`,
`alerts`, `tool_events`, `pilot_controls`, `pilot_allowlist`, `worker_heartbeats`.

Key guarantees:

- `call_feedback` has one overall rating and a free-text note. No seven-rating columns.
- One call job per `(trip, stop, manifest passenger)`.
- One call attempt per `(job, attempt number)`.
- One issue per call attempt.
- `issues` cannot be resolved without an owner, resolution note and resolved timestamp.
- Alerts cannot be acknowledged/resolved without an acknowledgement timestamp.
- Enums are stored as text with database `CHECK` constraints.
- Queue indexes: `call_jobs(status, due_at)`, `issues(status, severity)`, `alerts(status, severity)`.
- `tool_events` uses explicit string IDs; the hosted driver does not provide reliable `lastrowid` values.

### M1 — seed

- One trip: Pune → Mumbai, Deccan Voyager, bus `MH-12-PQ-4821`, conductor Suresh Pawar.
- Nine ordered stops; Pune Station is already departed, Wakad is next.
- Ten manifest passengers, seats 1A–5B, each mapped to one destination stop.
- Two labelled live testers; eight synthetic passengers.
- Only operator-configured numbers are allowlisted. Placeholder manifest numbers are never allowlisted.
- Calls default to **paused** until the pilot is explicitly configured.
- Seed is idempotent; `--reset --yes` recreates only the clean-subset rows and never touches legacy demo tables.

### Hosted database (Turso/libSQL)

- Turso database `busfeed-pilot` created in the private organization.
- The platform token was group-scoped and used only for setup. It was not written to the repo or `.env`.
  Rotate/revoke it after setup because it was shared in chat.
- The app uses a database-scoped token stored only in the gitignored `.env`.
- `sqlalchemy-libsql` 0.2 could not be installed locally (Rust build failure), and its WebSocket
  client was rejected by Turso (HTTP 400). The app therefore uses `libsql` 0.1.11 over HTTP through
  a small SQLAlchemy dialect (`app/db_libsql_dialect.py`).
- The dialect adds explicit BEGIN/COMMIT/ROLLBACK, foreign-key enforcement, a `QueuePool`, and
  SQLite-compatible exception translation. Transactions were verified on Turso.
- `alembic upgrade head` succeeded against the empty Turso database. Revision is `0002_clean_subset`.

### Verification

- Local tests: 16 passed.
- Turso seed: 1 trip, 9 stops, 10 manifest passengers, 2 live testers, 1 allowlisted number.
- Turso health: HTTP 200, `db_ok=true`, revision `0002_clean_subset`.
- Docker Compose: API healthy on revision `0002_clean_subset`, web returned HTTP 200, and the
  existing pre-Alembic volume upgraded in place. The smoke used local SQLite with Turso disabled.
- Legacy demo rows are not seeded on Turso. The old dashboard therefore has no legacy data there;
  M4 replaces that surface with the clean ops workspace.

### Next

M2: conductor trip view, mark-arrival, exceptions and conductor alerts, with call jobs created
only for the destination stop and only for allowlisted live testers.

## 2026-11-28 — M2

Scope: conductor trigger, call-job matching, exceptions, conductor alerts and the mobile view.

### API

- `GET /api/conductor/trips/current` and `GET /api/conductor/trips/{id}`.
- `POST /api/conductor/trips/{id}/stops/{stop_id}/arrive`.
- `POST /api/conductor/trips/{id}/stops/{stop_id}/exceptions`.
- `POST /api/conductor/trips/{id}/alerts`.
- `POST /api/conductor/alerts/{id}/acknowledge`.
- `GET /api/pilot/status`, `POST /api/pilot/pause`, `POST /api/pilot/resume`.
- Pydantic request/response models for every conductor action.
- A uniform domain error envelope for 404/409 responses. FastAPI validation remains 422.
- `get_db` now rolls back on an exception.

### Matching rules

- Arrival is idempotent. Marking the same stop twice returns the existing state and creates no new jobs.
- Jobs are created only for manifest passengers whose destination is the arrived stop.
- A passenger must also be a live tester and be on the active private allowlist.
- Synthetic passengers and placeholder numbers never create jobs.
- Jobs are due `CALL_DELAY_MINUTES` (8) after arrival, with `max_attempts = 2`.
- The unique `(trip, stop, manifest_passenger)` constraint is the final duplicate guard.
- The kill switch blocks new jobs and cancels `scheduled` jobs; it does not touch active calls.
- Calls are paused by default in the seed.

### Conductor view

- `/conductor` and `/conductor/trips/[id]` are mobile-first and bypass the legacy ops shell.
- The view shows the next stop, a large arrival button, the stop timeline, calls queued/completed/failed,
  active alerts, exceptions and a manifest summary.
- Arrival confirmation shows how many calls were queued and the due window.
- Exception sheet: passenger did not get off, stop changed/skipped, safety/medical, other.
- Safety/medical exceptions create an urgent alert automatically.
- Alert sheet: type, severity, related stop and message. Safety alerts are forced to urgent.
- Alerts can be acknowledged. Resolved alerts are hidden from the conductor view.
- No passenger phone numbers, transcripts or analytics appear on the conductor view.

### Verification

- Backend tests: 27 passed, including destination matching, allowlist gating, duplicate arrival,
  kill switch cancellation, safety exception escalation, acknowledgement and error envelopes.
- Web production build: passed; `/conductor` and `/conductor/trips/[id]` are present.
- Browser end-to-end: arrival on Wakad, paused-call confirmation, operational alert creation and
  refresh; Turso seed reset afterwards.
- Docker production stack against Turso: API and web healthy, `database=turso`,
  revision `0002_clean_subset`, `/conductor` returned HTTP 200 with the seeded trip.

### Notes

- The ops visual queue for exceptions and alerts is M4. M2 proves the records and exposes them
  through the conductor trip response.
- Calls marked while paused are recorded but not queued when calls resume; this is intentional
  kill-switch behavior and is called out in the UI.

### Next

M3: a separate worker with a mock provider, durable job polling, one retry at +10 minutes,
terminal-state guards, heartbeat and reconciliation.

## 2026-11-28 — M3

Scope: separate worker, durable job polling, mock provider, retry and recovery, cancel path,
heartbeat, and an explicit local-SQLite/Turso switch.

### Worker

- `app.worker` runs as its own process and as the `worker` service in Docker Compose.
- `python -m app.worker --once` performs one poll cycle for smoke tests.
- The worker uses `app.services.providers.MockCallProvider`, selected by `WORKER_PROVIDER=mock`.
  It never touches the telephone network. `MOCK_CALL_OUTCOME` selects `answered`, `no_answer`
  or `failed`.
- Polling is database-backed. Due jobs are claimed with a conditional
  `UPDATE ... WHERE status='scheduled' RETURNING id`; a second worker cannot claim the same job.
- An attempt is committed before the provider call. `CallAttempt` and `CallJob` then move through
  `queued → dialing → completed | no_answer | failed | cancelled`.
- A no-answer or provider failure retries once at +10 minutes. A second failure is terminal.
- Terminal attempts and jobs are guarded. A late provider result cannot move a completed call
  backwards.
- Recovery on startup requeues a claimed-but-not-started job. A job already marked dialing is
  failed, not redialled, because the provider may have accepted the first request.
- The kill switch blocks new dials and cancels `scheduled` and `queued` jobs; it does not touch
  an active dial.
- `GET /api/call-jobs` lists masked job/attempt state. `POST /api/call-jobs/{id}/cancel` is the
  explicit cancel path.
- `WorkerHeartbeat` is written on a throttled interval and surfaced in `/api/health` and
  `/api/integrations/status`. Docker has a worker healthcheck using the same heartbeat.
- The legacy settings integration card shows worker readiness; the conductor stop counts update
  as jobs complete. M4 will replace the legacy ops surface.

### Database switch

- `DB_BACKEND` is now `auto`, `sqlite` or `turso`.
  - `auto`: Turso when `TURSO_DATABASE_URL` is set, otherwise SQLite.
  - `sqlite`: always local SQLite, ignoring stray Turso variables.
  - `turso`: require `TURSO_DATABASE_URL`.
- Docker Compose defaults to `DB_BACKEND=sqlite`, so a shared compose file works with no cloud
  database and no Turso account.
- The private pilot `.env` is set to `DB_BACKEND=turso` to preserve the hosted Turso path.
- On local SQLite, the clean pilot trip is seeded at API startup when `SEED_SAMPLE_DATA=true`.
  The legacy and clean seeds remain separate; tests disable the automatic pilot seed and create
  the trip explicitly.
- The data layer still uses the same Alembic schema and seed on both backends.

### Verification

- Backend tests: 42 passed. New coverage includes due-time gating, completed attempts, one
  no-answer retry, failure retry, terminal-state guards, kill-switch cancellation of queued jobs,
  stale-claim recovery, stale-dial failure without redial, cancel endpoint, job listing,
  heartbeat freshness and throttling, and the database backend switch.
- Worker CLI smoke on local SQLite: a seeded Wakad arrival with a due job completed in one
  `--once` cycle; `job_status=completed`, one attempt.
- Web production build: passed; `/conductor` and `/settings` included.
- Docker local SQLite stack (`DB_BACKEND=sqlite`, separate Compose project): API, worker and web
  healthy. `/api/health` reported `database=sqlite`, schema `0002_clean_subset`, worker
  `status=running`, `ready=true`. The conductor page returned 200. Resuming calls and marking
  Wakad arrival created one job; after setting the due time back for the smoke, the worker
  completed it with one mock attempt and Wakad showed `calls_completed=1`.
- Heartbeat writes are throttled by `WORKER_HEARTBEAT_SECONDS` (15s default) to avoid a hosted
  database write on every 3s poll. Status changes and startup/stop still write immediately.
- The local Docker `/settings` page returned 200 and rendered the new **Call worker** card with a
  live heartbeat; `/conductor` also returned 200 with both the legacy demo and clean pilot seeds.
- Worker Turso smoke: the same arrival → due job → `--once` flow reported `database=turso`,
  `status=completed`, one attempt. `UPDATE ... RETURNING` works through the libsql HTTP dialect.
- Turso was reset afterwards: 0 jobs, 0 alerts, 0 exceptions, Wakad pending, calls paused,
  heartbeat cleared.
- The private `.env` now has `DB_BACKEND=turso`; Docker Compose defaults to `sqlite` when no
  backend is specified.

### Next

M4: ops Home, Feedback, Issues and Trips, including issue resolution with owner and action note.

## 2026-11-29 — M4

Scope: the clean ops workspace, its APIs, a local historical demo trip and the desktop theme.

### Ops APIs

- `GET /api/ops/home` — urgent alerts, attention issue queue, today’s trips, recent feedback,
  pilot status, worker heartbeat and daily stats.
- `GET /api/feedback` — filterable by rating, language and whether an issue exists.
- `GET /api/feedback/{call_id}` — rider, trip, stop, masked phone, transcript, feedback, issue,
  alerts and tool evidence.
- `GET /api/issues` and `GET /api/issues/{id}` — queue and full evidence.
- `PATCH /api/issues/{id}` — owner, status and action note.
- `GET /api/trips` and `GET /api/trips/{id}` — trip board, stops, manifest, call jobs/attempts,
  issues, alerts and conductor exceptions.
- `POST /api/alerts/{id}/acknowledge` and `POST /api/alerts/{id}/resolve`.
- All passenger phone numbers are masked in responses. No recording playback is exposed.

### Resolution rules

- Resolving an issue requires a non-empty owner and a non-empty action note.
- The server returns a 409 with a clear message if either is missing; the UI also validates.
- A resolution adds an `IssueNote` of kind `resolution`.
- Reopening clears `resolved_at` but keeps the resolution note and appends a status-change note.
- Owner assignment and status changes add notes, so the note history is the audit trail.

### Local ops demo data

- `app/domain/ops_demo.py` creates one completed historical trip, separate from the active pilot.
- The historical trip has 8 synthetic riders, 6 completed demo calls, 6 feedback records, 5 issues
  and 3 alerts (stop mismatch urgent, safety urgent, operational acknowledged).
- The active pilot trip is untouched. The demo trip is only seeded on local SQLite when
  `SEED_OPS_DEMO=true`; it is never applied to Turso.
- `python -m app.seed_clean --with-ops-demo` adds it explicitly.

### Ops UI

- New primary shell: Home, Feedback, Issues, Trips and Conductor view. The legacy calls, journeys,
  passengers, simulator and campaign links are removed from the navigation.
- The shell no longer hardcodes campaign progress, engine status or a user identity. It shows a
  real pilot status card and worker heartbeat, with pause/resume controls on Home.
- Home: urgent strip, four real stat cards, attention queue, trip cards and recent feedback.
- Feedback: rating/language/issue filters and a full evidence screen with transcript, masked phone,
  stop confirmation, callback and linked alerts.
- Issues: status/severity/category filters, a resolution panel with owner + action note, reopen,
  and a note history.
- Trips: status filters, active/completed cards, a stop timeline, manifest, call attempts, issues,
  alerts and conductor exceptions.
- Mobile/tablet layout: the side-view browser at 803px collapses the shell to the mobile menu and
  uses compact table columns; the conductor route remains outside the ops shell.
- Theme: keeps the existing paper/forest/orange palette, serif display type and card primitives.
  The conductor view and the ops pages share the same tokens.

### Verification

- Backend tests: 49 passed, including the M4 APIs, masked phones, resolution validation and reopen,
  alert acknowledgement/resolution, trip counts and ops demo seed idempotency.
- Web production build: passed; `/`, `/feedback`, `/feedback/[id]`, `/issues`, `/issues/[id]`,
  `/trips` and `/trips/[id]` are present.
- Local SQLite run: API on `127.0.0.1:8000`, worker heartbeat ready, web on `localhost:3000`.
- Browser verification: Home, Feedback, Issues, Issue detail, Trips and Trip detail rendered.
  Resolving the Khandala issue with owner `Ops Lead` and an action note persisted, showed the
  resolved summary and added comment/resolution notes to the history.
- The side-view browser rendered the app at 803px; compact table columns were added after the
  first pass so the issue and feedback tables fit without cutting the primary data.

## 2026-11-29 — M5

Scope: the live Bolna path for the clean schema, the named-tunnel setup and the
demo-use-case catalogue.

### Provider and worker

- `BolnaCallProvider` posts the pilot call with `agent_id`,
  `recipient_phone_number` and the trip/stop/passenger/language `user_data`.
- A successful provider response returns `IN_PROGRESS` with the Bolna
  `execution_id`. The worker persists the id immediately, then keeps the job
  `dialing` until the terminal webhook. It never creates a second attempt while
  the first call is still live.
- The dial gate re-checks `is_live_tester`, the active `pilot_allowlist` and the
  demo `TEST_PHONE_NUMBER` lock immediately before dialling. Synthetic or
  de-allowlisted numbers are cancelled, not sent to Bolna.
- The provider also refuses a non-tester or a non-test number in demo mode.
- Recovery leaves a live attempt with a provider execution id alone for
  `WORKER_LIVE_STALE_SECONDS` (1800s) and only then fails it with a missing
  webhook error. The recovery return value now counts only jobs actually failed.
- `CallAttempt.provider_data` stores selected webhook fields for audit; the
  migration is `0003_live_call_audit`.

### Pilot agent tools

- New token-protected routes under `/api/agent/tools/pilot/*`:
  `trip-context`, `record-feedback`, `flag-stop-mismatch` and `flag-safety`.
- The pilot dependency returns 503 when `AGENT_TOOL_TOKEN` is unset and 401 for
  a missing or wrong token. There is no open-token fallback.
- `trip-context` returns the trip, stop, passenger first name, seat, language,
  stop list, `late_night`/`ask_safety`, `has_feedback`, `has_issue` and the
  current pause state.
- `record-feedback` upserts one `CallFeedback` and at most one `Issue`. A
  repeated call updates the same issue instead of creating a second one.
- `flag-stop-mismatch` writes `stop_confirmed=false`, one `stop_boarding` issue,
  and one `stop_mismatch` alert. The alert is urgent only when
  `still_onboard=true`; a safe-elsewhere mismatch is a warning.
- `flag-safety` writes `reached_safely=false`, one critical safety issue and one
  urgent safety alert.
- Every tool call writes a `ToolEvent` with source `agent`. The demo seed uses
  the same tool names and evidence shape.

### Webhook

- `/api/webhooks/bolna` now dispatches a payload with `user_data.call_attempt_id`
  to the clean handler; legacy payloads keep the old path.
- The clean handler requires `BOLNA_WEBHOOK_TOKEN` (503 if unset, 401 if wrong)
  and checks the Bolna agent id when both sides provide one.
- Statuses are normalized. `call-disconnected` stays `in_progress` until the
  final `completed` event, so the transcript and extracted fields are not lost.
- A terminal webhook creates the transcript turns, stores selected provider
  fields, applies the one-retry policy and finalizes the attempt and job in one
  transaction with the idempotency row.
- Feedback can be recovered from Bolna `extracted_data` and is marked
  `fallback`. Alerts and issues are not inferred from free text; they require a
  tool call.
- Duplicate webhooks return `duplicate=true`; a late status cannot move a
  terminal attempt backwards.

### Post-call capture

- The full terminal webhook is stored gzip-compressed in `stored_webhooks`
  (`0004_webhook_payloads`). The row keeps the raw/compressed byte counts, the
  SHA-256 hash, status, event key and linked attempt.
- Only `completed`, `no_answer`, `failed` and `declined` are stored by default;
  interim status chatter is skipped. Duplicate deliveries reuse the same row.
- The stored blob is the exact raw request, not a re-serialized Pydantic object.
  `scripts/inspect_webhook.py` decompresses it by attempt id or event key.
- The selected fields on `CallAttempt.provider_data` stay small; the transcript
  lives in `call_attempt_turns`, and the compressed blob is the audit copy.
- `apply_post_call_extraction` processes explicit Bolna `extracted_data` into
  feedback, at most one issue, and stop-mismatch/safety alerts. It only fills
  gaps: an agent tool call remains authoritative and its values are never
  downgraded. Free text is not turned into an urgent alert.
- Post-call writes are marked `feedback.source=fallback` and alert source
  `system`; the audit `ToolEvent` is `post_call_extraction` with source
  `webhook`, so the ops screen does not pretend the agent called a tool.
- If Bolna structured data is absent, a conservative transcript fallback reads
  only an explicit "N out of 5" rating and the call summary. It never infers an
  issue or an urgent alert from free text; that audit event is
  `post_call_fallback`.

### Tunnel and agent setup

- `infra/cloudflared/config.example.yml` routes only
  `/api/agent/tools/pilot/*` and `/api/webhooks/bolna`; every other path is 404.
- `docker compose --profile tunnel up` starts the named tunnel alongside the
  private API. `infra/cloudflared/config.yml` and credentials are gitignored.
- `integrations/bolna/agent/agent.json` is the committed agent spec and
  `prompt.md` is the system prompt. Deployment values are
  `${API_PUBLIC_URL}`, `${AGENT_TOOL_TOKEN}` and `${BOLNA_WEBHOOK_TOKEN}`
  placeholders rendered from `.env`; no host, token, phone number or agent id is
  committed.
- `scripts/create_pilot_agent.py` renders the spec, creates the four-tool agent,
  points its webhook at `/api/webhooks/bolna`, writes the agent id to `.env` and
  verifies the live object against the spec.
- `scripts/sync_bolna_agent.py check|export|apply` compares, captures or applies
  the agent. `check` exits non-zero on config, prompt, host or token drift and
  never prints a secret. `export` refuses to overwrite the pilot spec when the
  live agent name differs, so the legacy agent cannot be captured by accident.
- `prompt.md` documents the Hinglish/Marathi style, the 90-second flow, the
  late-night safety question, the one-issue rule and the exact tool sequence.
- The duplicated legacy scripts and prompt files were removed; git history keeps
  the prototype path.

### Demo use cases

- `docs/planning/demo-use-cases.md` maps every seeded and live case to the
  agent tools and the expected ops state.
- The local historical trip now has 8 call jobs: 6 completed calls, one
  no-answer job with two attempts and one failed dial.
- Every completed demo call has `trip_context`, `record_feedback` and, where
  relevant, `flag_stop_mismatch` or `flag_safety` tool events. The feedback
  detail page shows the same trace the live agent produces.
- The active pilot trip (`trp_demo_001`) is untouched.

### Arrival timer override

- `CALL_DELAY_MINUTES` sets the default wait (8 minutes); the per-job action
  overrides it.
- Ops can see a live countdown in the trip's Call coverage panel and click
  `Reschedule now` to move a scheduled job's `due_at` to the current time.
- `POST /api/call-jobs/{job_id}/reschedule-now` only accepts a scheduled job and
  refuses queued, dialing, terminal and paused-call states. A conditional update
  means a worker claim cannot be overwritten.
- Trip detail now returns `calls_paused`, so the action is replaced by
  `Calls paused` while the kill switch is on.
- Tests cover the service, the API endpoint, the arrival-to-dial path and the
  paused/queued/terminal rejections.

### Ops list UX

- Issue and feedback filters moved out of the top filter bar and into the
  column headers: search in the issue/rider column, dropdowns for category,
  severity, status, owner, stop, rating, feedback note, issue and call language.
- The feedback API now accepts `stop_id` and `has_note`; the page fetches an
  unfiltered facet query so stop options do not collapse after a filter.
- Page eyebrows and duplicated panel kickers were removed. The home title now
  carries today's date directly.
- The trip board status chips became a dropdown, and a compact mobile filter bar
  keeps the controls available when the table headers collapse.
- Web production build and TypeScript both pass.

### Demo assets (removed before submission)

- `docs/demo-flow.md` is the step-by-step 7-minute pilot walkthrough, with a
  pre-flight reset, speaker lines, a 90-second version and a Q&A cheat sheet.
- `docs/BusFeed_Demo_Deck_v0.pdf` is the first cut. `docs/BusFeed_Demo_Deck_v1.pdf`
  is the 8-slide human-voice version: the 8–10 minute window and the "they pick
  up" point, one ops dashboard, the stack, and the pilot ask. The trust and
  proof slides were removed. `docs/generate_demo_deck.py` regenerates v1 from
  `docs/demo_deck/` images.
- The walkthrough uses the mock provider and seeded historical trip. It does not
  claim a live Bolna call.
- `docs/live-call-runbook.md` covers the optional real-call segment: named
  tunnel, allowlist and manifest seeding, pilot agent creation, pre-flight call,
  on-stage tester script and fallbacks.

### Verification

- Backend tests: 89 passed, including the live provider payload, non-terminal
  attempt handling, token gates, trip context, feedback/issue writes, urgent
  mismatch/safety alerts, idempotent tool calls, allowlist and demo-number
  blocks, webhook finalization, the one-retry policy, fallback feedback without
  fabricated alerts, token/agent checks, live recovery, the late-night flag and
  the committed Bolna spec (rendering, secret-free export round-trip, route and
  enum alignment, missing values and diff paths).
- Web production build: passed (no M5 UI changes; M5 is backend-only).
- Alembic: fresh SQLite database reached `0004_webhook_payloads`.
- Local smoke: a fake live provider kept the job dialing, the four tools wrote
  feedback/issue/alert rows, the completed webhook finalized the attempt with
  transcript and cost, and a duplicate webhook was a no-op.
- M0–M4 is committed at `c428db6` (branch `m4-clean-subset`), so the UI worktree starts from the M4 base. M5 is intentionally left uncommitted on `main` until that worktree exists, so the UI branch does not inherit the backend changes.

### Next

- Create the named tunnel hostname and run one real allowlisted call.
- Create/verify the pilot Bolna agent with the live prompt and tools.
- M6: adaptive prompt, Marathi live quality test and the safety conversation.
