# BusFeed — current-state audit

> **Status:** audit only. This is not an approved product plan, architecture or UI direction.
> It exists to give us a shared list of what is real, what is demo scaffolding, and what must be decided before more code is written.
>
> Basis: four read-only audits of the current working tree — UI/UX, backend/API/data, product scope, and live integration/operations. No live call was placed for this audit. The public tunnel recorded in the docs is currently unreachable, so the Bolna tool/webhook chain cannot run end-to-end right now.

## 1. Verdict

BusFeed is a **convincing demo of a feedback loop**, not yet an operating feedback product.

The mock path works and is tested. The call-detail record, multilingual conversation and seeded edge cases are real assets. But the product currently depends on a human clicking “simulate” or “test call”; the automated journey → consent → call → feedback → complaint → action loop does not exist.

The biggest problem is not missing polish. It is that several screens and settings **claim capabilities the backend does not enforce**, and the public deployment exposes mutation and PII surfaces with no authentication.

## 2. What is genuinely working

- One-command Docker demo with synthetic data and no keys required.
- Journey, passenger and call browsing.
- Call log with search, filters and CSV export.
- Call detail with transcript, structured ratings and complaint evidence.
- Deterministic Hindi/Marathi/English simulator with quick replies, browser voice and opt-out.
- Consent gate before simulator and live calls.
- Four Bolna agent tools and a validated webhook contract.
- FAQ lookup with seeded answers.
- One documented live Bolna call; the agent exists and is processed.
- Eight tests covering the simulator, opt-out, webhook idempotency and fallback.
- Coherent visual identity and a few strong reusable primitives.

## 3. What is demo theatre or junk

### Product claims that are not true in code

| Claim | Reality |
|---|---|
| Campaign calling window, retries, daily cap and language rules are enforced | Stored and displayed; never read by the call path. |
| Enabled questions drive the mock engine and agent prompt | Simulator copy and Bolna prompt are hardcoded. |
| The simulator uses the same path as a live call | Same tables, different pipeline: direct ORM writes and fabricated tool events. |
| Dashboard updates instantly | No realtime layer; updates on navigation/refresh. |
| The recording is not exposed | A recording player renders whenever a URL exists. |
| Live calling supports English, Hindi and Marathi | Agent is configured Hindi-first; Marathi/English live quality is unverified. |
| A human callback closes the loop | Only a callback flag and “Mark resolved”; no owner, callback task, note or passenger contact. |

### UI junk

- Hardcoded “Campaign live”, “74% covered”, “Voice engine READY” and user/workspace identity.
- “Test call” as a primary nav item.
- Marketing hero/closing/guardrail blocks inside the operator console.
- Duplicate four-stat rows on every list screen.
- Read-only Passengers page with no actions.
- Hardcoded database “Ready” badge and tool events always shown as “OK”.
- Fabricated tool latencies and synthetic call durations presented as operational data.
- Dead imports, helpers, props and CSS; 4,500-line global stylesheet for seven screens.
- Mobile tables that horizontally scroll; no route-level loading/error states.
- Filters that are client-only and lost on navigation.
- No complaints route or queue; four complaints on Overview is the whole workflow.

### Backend/API junk

- Public `demo/reset` and `demo/backfill-feedback` endpoints.
- Public live-call form/endpoint with no auth, rate limit or spend cap; `CALL_MODE` does not gate it.
- Open agent tools when tokens are unset; open webhook when its token is unset.
- Question editing, campaign policy fields, `attempt_number`, `is_test`, `recent_calls`, `recent_activity`.
- Unused `GET /journeys/{id}` and `GET /passengers/{id}` routes.
- Duplicated feedback writers: agent tools, webhook, fallback regex and simulator.
- Fallback regex invents ratings/complaints and fabricates tool events.
- `provider_data` duplicates full provider payload; `payload_hash` is unused.
- Fake tool events/backfill are displayed as audit evidence.
- `GET /calls` calls a page length “total”.
- Overview computes metrics in Python over all rows and mixes seed, simulated and live calls.

## 4. Structural gaps

### Core loop
- No booking-system or journey-completion ingestion.
- No scheduler, queue, retry worker or campaign runner.
- No automatic post-journey trigger.
- No reconciliation for missed, unmatched or out-of-order webhooks.
- No live opt-out tool; the prompt promises an opt-out that is not persisted.
- Complaints have no owner, callback task, notes, SLA or passenger acknowledgement.

### Data and architecture
- No admin auth, roles or tenant isolation.
- No `company_id` outside `Company`.
- `Passenger.phone_e164` and `Call.provider_call_id` are not unique.
- `Journey` cannot represent a booked/in-progress journey because `completed_at` is required and status defaults to completed.
- One complaint per call; multi-issue calls lose data.
- No migrations (`create_all` only); demo reset is `drop_all`.
- No feedback provenance; spoken, webhook-inferred, seed and simulator ratings are indistinguishable.
- Status transitions are not enforced; a late webhook can regress a completed call.
- Webhook state update and idempotency record are committed in separate transactions.
- SQLite has no WAL/busy-timeout setup; no queue; in-memory simulator sessions are process-local.
- No structured logs, request IDs, metrics, error tracking, backups or retention.

### Security/privacy
- Public proxy exposes every API, including transcripts, complaint text, recording URLs and mutations.
- Real test number is dialled by an unauthenticated endpoint when live keys are present.
- Consent defaults to `granted`; no source, timestamp, version or proof.
- No DND/TRAI check, recording consent or AI disclosure in the first spoken sentence.
- `.env` in this workspace is live-configured. Do not zip or share the folder without removing it.

## 5. Recommended cut list

These are candidates to remove from the product’s main surface, not necessarily delete immediately:

1. Public live-call form and unauthenticated live-call endpoint.
2. Public demo reset/backfill endpoints and the reset button.
3. Campaign guardrail controls until they are enforced; replace with read-only truth.
4. Question editor until it changes the conversation.
5. Hardcoded campaign/voice-engine/user status in the shell.
6. Recording player and recording URL from public payloads.
7. “Test call” as primary navigation; move to a demo/QA area.
8. Duplicate stats and marketing blocks on list screens.
9. Fabricated latencies, durations and fallback tool events.
10. Multi-vertical and billing copy until it is built.
11. Dead routes, unused helpers and duplicated tone/status logic.

## 6. Recommended keep list

- Call log + call detail as the canonical evidence view.
- Simulator as a clearly labelled demo/QA harness.
- Seeded edge cases, reduced to a coherent pilot slice.
- Consent gate and simulator opt-out.
- Four agent tools + webhook contract.
- FAQ lookup.
- Docker zero-key demo.
- Existing visual identity and small UI primitives.

## 7. Recommended add list

Only after the product decisions below:

- Admin auth, roles and tenant boundary (or a single-operator deployment decision).
- Journey completion ingestion (CSV/webhook first).
- Campaign runner with window, attempts, retry spacing, cap, pause and reconciliation.
- Live opt-out + consent ledger + recording/AI disclosure.
- Complaint queue with owner, notes, callback, SLA and resolution evidence.
- Feedback provenance and one merge path across simulator/webhook/agent.
- Idempotent live-call placement and terminal-state guards.
- Migrations, backups, retention and a stable host.
- Structured logging, metrics, dead-letter/replay and cost controls.
- Tests for auth, live path, campaign enforcement, out-of-order webhooks and consent.

## 8. Decisions required

Ordered by how much they constrain everything else:

1. **What is the next milestone?** A polished synthetic demo, a design-partner pilot with real calls, or a production foundation. These require different scopes.
2. **Who is the primary daily user and one job?** Campaign/ops lead, support agent, or safety lead. Decide whether the home screen is a queue or a dashboard.
3. **Are complaints a workflow or a flag?** If workflow: owner, notes, callback, SLA, resolution evidence. If flag: remove “Mark resolved” and the queue pretence.
4. **Is the simulator a demo tool or operator QA tool?** It should not remain a peer of Calls either way.
5. **What triggers a journey completion, and what is the system of record?** Booking API, CSV, partner webhook or manual. Without this the core loop stays manual.
6. **Is the first deployment single-operator or multi-tenant?** Add `company_id` now only if multi-operator is real within the planning horizon.
7. **What is the consent/compliance bar for the next milestone?** Synthetic only, or real passengers with consent evidence, DND, AI disclosure and retention.
8. **Which languages are launch-critical, and what is the quality bar?** Hindi/Hinglish and English only, or Marathi too? What is the fallback when STT/TTS fails?
9. **What does “closed loop” mean, and who owns each step?** Callback, resolution note, refund, or passenger notification.
10. **What are the three to five success metrics, with exact definitions?** Answer rate, completion, complaint closure, cost per feedback, route/service trend.

## 9. Proposed planning sequence

Do not start with a CSS rewrite or another feature.

1. Answer decisions 1–3.
2. Write a one-page product brief: user, job, demo story, success metrics, non-goals.
3. Build the target screen list and primary object model; review before styling.
4. Write the MVP feature table with must/should/cut/defer.
5. Define the API contract and data-model changes for that MVP.
6. Only then create a milestone plan and start cleanup.
