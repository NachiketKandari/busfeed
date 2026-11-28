# BusFeed — clean subset milestones v0.1

> Status: M0–M4 complete. M5 live path is implemented and tested locally; one real allowlisted call is pending the named tunnel and tester confirmation. Evidence is in `build-log.md`.
> Plans approved: product brief, target experience, clean-subset architecture.
> Current stack stays FastAPI + Next.js + SQLite/Turso + Docker + Bolna.
> No milestone starts until the previous one is reviewed.

## Ground rules

- Every milestone must be demoable and tested.
- No control ships unless it actually enforces something.
- Synthetic passengers are never dialled. Only the private live-tester allowlist can ring.
- The dashboard and conductor pages stay private. Only agent tools and the webhook are exposed.
- The kill switch exists from the first call-job milestone.
- Stop for review after each milestone. Do not roll into the next one automatically.

## Milestone map

| # | Milestone | Outcome | Main risk |
|---|---|---|---|
| M0 | Baseline and backup | Current state is safe to change; tests/build baseline recorded | Losing the existing demo DB |
| M1 | New schema and seed | One trip, stops, manifest, testers, jobs, feedback, issues, alerts | Over-modeling before the first flow works |
| M2 | Conductor trigger | Conductor can mark arrival and create the right call jobs | Matching/allowlist bugs |
| M3 | Worker with mock provider | Jobs become calls, retry once, terminal states hold | Scheduler/idempotency bugs |
| M4 | Ops workspace | Home, feedback, issues, trips, resolution | Rebuilding old dashboard bloat |
| M5 | Live Bolna path | One real call from stop arrival, with tools and webhook | Tunnel/agent/tool failure |
| M6 | Adaptive call and safety | 90-second script, stop mismatch, late-night safety, Marathi gate | Conversation quality |
| M7 | Cleanup and hardening | Old surfaces removed, tests/CI/docs updated | Leaving dead code/claims behind |
| M8 | Pilot run | 1–3 testers, real trips, issues resolved, retro | Operational surprises |

## M0 — Baseline and backup

### Deliverables
- Back up the current SQLite database and `.env` handling instructions.
- Run and record the current test suite, web build and Docker smoke test.
- Add Alembic to the project so the schema can change safely.
- Create a short `docs/planning/build-log.md` for decisions made during the build.

### Acceptance
- A restore path exists for the current DB.
- Baseline tests/build pass.
- Alembic is installed and can create an empty migration.
- No product behavior changes.

## M1 — New schema and seed

### Deliverables
- Initial migration for the clean-subset entities:
  - journey/trip, trip stops, manifest passengers, call jobs, calls, call turns, feedback, issues, alerts, agent events, webhook events, pilot controls.
- Seed command for one route, one trip, ordered stops and an 8–12 passenger manifest.
- 1–3 passengers flagged as live testers; all others flagged synthetic/demo-only.
- Remove the seven-rating model from the new schema.
- A seed report that prints the trip, stops, manifest and live testers (masked phones).

### Acceptance
- `alembic upgrade head` works from an empty DB.
- Seed is idempotent.
- A manifest passenger can be matched to exactly one destination stop.
- Live testers are explicitly distinguishable from synthetic passengers.
- Tests cover the seed and basic relationships.

## M2 — Conductor trigger and call jobs

### Deliverables
- Conductor mobile route for the current trip.
- Stop list with mark-arrival action.
- Four exception types.
- Conductor-created alerts.
- Arrival creates call jobs only for:
  - passengers whose destination is that stop;
  - passengers flagged as live testers and present on the private allowlist.
- Jobs are scheduled at arrival + 8 minutes.
- Duplicate arrival does not create duplicate jobs.
- Kill switch prevents new jobs/calls.

### Acceptance
- Synthetic passengers never create dialable jobs.
- No job is created for a passenger whose destination is a different stop.
- Calling arrival twice is idempotent.
- The conductor sees how many calls were queued.
- Exception and alert records are visible to ops.
- Tests cover matching, allowlist and duplicates.

## M3 — Worker with mock provider

### Deliverables
- Separate worker process.
- Database-backed job polling.
- A test-only mock provider that simulates answer/no-answer/failure.
- Call state machine and retry at +10 minutes.
- Worker heartbeat, health status and cancel path.
- Terminal-state guards.

### Acceptance
- A due job becomes a call attempt.
- No-answer schedules exactly one retry.
- A terminal call cannot regress.
- Kill switch cancels scheduled work and blocks new dials.
- Worker restart does not duplicate a job.
- Tests cover the scheduler, retry, cancel and terminal states.

## M4 — Ops workspace

### Deliverables
- Ops home: urgent strip, attention queue, today’s trips, recent feedback.
- Feedback list and feedback detail with transcript/evidence.
- Issues list and issue detail.
- Trips list and trip detail: conductor, bus, stops, manifest, call status, issues and alerts.
- Resolution: owner (self) + required action note.
- Remove the old campaign/question/passengers nav from the primary experience.

### Acceptance
- An issue cannot be resolved without an action note.
- A stop mismatch and safety alert are visible in the urgent strip and trip detail.
- Feedback is readable without the old rating grid.
- Ops can see conductor, bus and rider information for follow-up.
- Desktop is usable; conductor mobile view remains usable.
- No hardcoded campaign/engine/user status.
- Tests/build pass.

## M5 — Live Bolna path

### Deliverables
- Go? No — FastAPI Bolna client, agent tools and webhook against the new schema.
- Agent tools: trip context, record feedback, flag stop mismatch, flag safety under `/api/agent/tools/pilot/*`.
- Agent token required; webhook token required; no open fallback.
- Named Cloudflare Tunnel limited to the agent-tool and webhook paths.
- One live test call to an allowlisted tester.

### Status
- Implemented: live Bolna provider, clean agent tools, webhook finalization, allowlist gate, live-call recovery window, named-tunnel config and the pilot agent script.
- Implemented: full terminal webhook capture as a gzip BLOB in `stored_webhooks`, with post-call structured extraction into feedback, one issue and stop-mismatch/safety alerts. A conservative transcript fallback records only a rating and summary when structured data is absent. Agent tool evidence wins over the fallback.
- Pending: the tunnel hostname and one real allowlisted test call. The live-path behaviour is covered by `tests/test_live_path.py` without dialling.
- Demo cases are catalogued in `demo-use-cases.md` and seeded into the local historical trip with tool evidence.

### Acceptance
- A conductor arrival creates a real call to an allowlisted number.
- The agent receives the correct trip, stop, passenger and language context.
- Feedback and any issue/alert are persisted.
- The webhook finalizes the call and transcript.
- Synthetic or non-allowlisted numbers are rejected.
- Kill switch stops new calls immediately.
- Test call evidence is recorded in the build log.

## M6 — Adaptive call and safety

### Deliverables
- 90-second adaptive prompt: confirm stop → overall rating → what went well/wrong → one issue → optional callback.
- Stop-mismatch conversation and still-onboard path.
- Late-night safety question between 21:00 and 07:00.
- Marathi quality test; fallback to Hindi with disclosure if it fails.
- Prompt/tool versioning in the repo.

### Acceptance
- A call can produce no issue, one issue, a mismatch, or a safety alert.
- The agent does not read a seven-question survey.
- Late-night calls ask the safety question.
- Marathi is either verified on a live test or explicitly marked as fallback.
- Transcript and structured fields agree.
- No fabricated tool events.

## M7 — Cleanup and hardening

### Deliverables
- Remove public live-call form, public reset/backfill, campaign editor, question editor, FAQ and recording player.
- Remove unused endpoints, dead helpers and hardcoded status.
- Consistent API errors, request IDs and structured logs.
- Tests for auth tokens, webhook ordering, mismatch, safety and resolution.
- Update Docker Compose, CI, README, architecture, demo script and submission docs.

### Acceptance
- No public mutation endpoint remains.
- No fake latency/status/tool event remains.
- `docker compose up --build` works with no keys.
- Tests, web build and Docker smoke test pass.
- Docs match the actual product.

## M8 — Pilot run

### Deliverables
- 1–3 live testers configured on the allowlist.
- One or two real trips.
- Runbook: start, pause, retry, escalate, stop.
- Pilot metrics: calls attempted/completed, feedback captured, issues opened/closed, mismatches, safety flags.
- Retro: what worked, what broke, what to build next.

### Acceptance
- At least one end-to-end live call triggered by stop arrival.
- At least one issue resolved with owner + note.
- At least one mismatch or safety path exercised (or explicitly tested).
- No synthetic number dialled.
- Kill switch verified.
- Decision recorded on whether to continue, fix or stop.

## First build slice

Start with **M0 and M1 only**. They are infrastructure and data, not UI.

Stop after M1 for review:
- show the new schema;
- show the seeded trip, stops and manifest;
- confirm the live-tester labelling;
- then proceed to the conductor trigger.
