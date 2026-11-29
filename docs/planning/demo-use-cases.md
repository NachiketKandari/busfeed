# Demo use cases

This is the scenario catalogue for the private pilot. Each case is mapped to
the Bolna agent's tool calls and to the rows the ops workspace shows. The
seeded cases live on the local historical demo trip; the live cases are
exercised by `apps/api/tests/test_live_path.py` or by a real allowlisted call.

The active pilot trip (`trp_demo_001`) stays clean: only its 1–3 labelled live
testers are dialled, and only after the conductor marks their stop arrived.
Synthetic riders are never dialled. The historical demo trip is local-only and
never seeded on Turso.

## Tool contract

The pilot agent is instructed by `integrations/bolna/agent/prompt.md` and
configured by `integrations/bolna/agent/agent.json`.
It has exactly four tools:

| Tool | Endpoint | What it writes |
|---|---|---|
| `get_trip_context` | `POST /api/agent/tools/pilot/trip-context` | Nothing; returns trip, stop, passenger first name, seat, language, stop list, `late_night`/`ask_safety`, `has_feedback`, `has_issue`. |
| `record_feedback` | `POST /api/agent/tools/pilot/record-feedback` | `CallFeedback` (rating, note, stop confirmed, reported stop, safe arrival, callback) and at most one `Issue`. |
| `flag_stop_mismatch` | `POST /api/agent/tools/pilot/flag-stop-mismatch` | `CallFeedback.stop_confirmed=false`, one `Issue` (`stop_boarding`), one `Alert` (`stop_mismatch`). Urgent only when `still_onboard=true`. |
| `flag_safety` | `POST /api/agent/tools/pilot/flag-safety` | `CallFeedback.reached_safely=false` and `safety_detail`, one `Issue` (`safety`, critical), one urgent `Alert` (`safety`). |

The webhook (`POST /api/webhooks/bolna`) finalizes the `CallAttempt` and
transcript. It can recover a rating and note from Bolna `extracted_data` and
marks that feedback as `fallback`; it does not invent an alert or issue. Alerts
come only from the agent tools.

All pilot tool calls and the webhook require their shared token. There is no
open-token fallback.

## Seeded historical trip

`trp_demo_history_001` is a completed Pune → Mumbai trip with all synthetic
riders. It is added by `python -m app.seed_clean --with-ops-demo` or
`SEED_OPS_DEMO=true` on local SQLite.

| # | Case | Rider | Agent tools | Expected ops state |
|---|---|---|---|---|
| 1 | Clean 5★, no issue | Isha Kulkarni, 2A, Marathi, Hinjewadi | `get_trip_context`, `record_feedback` | Feedback 5/5, no issue, no alert. |
| 2 | Punctuality complaint + callback | Rohan Mehta, 2B, English, Talegaon | `get_trip_context`, `record_feedback`, (operational flag represented as an acknowledged warning alert) | 2/5, `punctuality` high, `callback_requested=true`, warning alert acknowledged by Ops Lead. |
| 3 | Cleanliness issue in review | Kabir Shaikh, 3A, Hindi, Lonavala | `get_trip_context`, `record_feedback` | 3/5, `cleanliness` medium, owner Ops Lead, status `in_review`, action note in history. |
| 4 | Stop mismatch, passenger still onboard | Meera Joshi, 3B, Marathi, Khandala → Vashi | `get_trip_context`, `record_feedback`, `flag_stop_mismatch` | 1/5, `stop_boarding` critical, urgent `stop_mismatch` alert, `still_onboard=true`, `reported_stop_name=Khandala`. This is `att_demo_hist_04`, issue `iss_demo_hist_04`, alert `alt_demo_hist_04`. |
| 5 | Safety escalation | Aditya Patil, 4A, Marathi, Vashi | `get_trip_context`, `record_feedback`, `flag_safety` | 2/5, `safety` critical, urgent `safety` alert, `reached_safely=false`, safety detail in the feedback. |
| 6 | Staff issue, resolved | Sara Khan, 4B, Hindi, Dadar | `get_trip_context`, `record_feedback` | 4/5, `staff` low, resolved with owner Ops Lead and a resolution note. |
| 7 | No answer, one retry, still no answer | Vivaan Rao, 5A, English, Mumbai Central | No agent tools; webhook `no-answer` twice | Job `job_demo_hist_07` is `no_answer` after two attempts, 10 minutes apart. The trip shows both attempts. |
| 8 | Call failed before connecting | Nisha Pawar, 5B, Marathi, Mumbai Central | No agent tools; webhook `failed` | Job `job_demo_hist_08` is `failed`, with the provider error on the attempt. |

Each completed demo call carries `ToolEvent` rows (`trip_context`,
`record_feedback`, and `flag_stop_mismatch`/`flag_safety` where relevant), so
the feedback detail page shows the same tool trace the live agent produces.

### Click-through checks

- **Home** — 2 urgent alerts (stop mismatch + safety), 4 open issues, 6
  completed calls today, 6 feedback rows.
- **Feedback** — 6 completed calls. Filter Marathi, 1★, or “with issue”.
  Open `att_demo_hist_04` to see the mismatch evidence and the three tool
  events.
- **Issues** — 5 issues across safety, punctuality, cleanliness, stop/boarding
  and staff. `iss_demo_hist_04` is the critical open mismatch; `iss_demo_hist_06`
  is resolved and can be reopened.
- **Trips** — the historical trip shows 8 call jobs: 6 completed, 1 no-answer
  with two attempts, 1 failed. The trip detail shows the stop timeline and
  manifest.

## Live and test-only cases

These are not seeded on the historical trip because they depend on the live
agent or the call state machine. They are covered by
`apps/api/tests/test_live_path.py`; the test names are the reproducible case.

| Case | How the agent handles it | What to verify |
|---|---|---|
| Clean call, no issue | `get_trip_context` → rating → `record_feedback` with `issue_category=null` | `CallFeedback` saved, no issue, no alert. |
| One issue with callback | `get_trip_context` → `record_feedback` with `issue_category`, `issue_description`, `callback_requested=true` | One issue, callback flag on feedback, note history. |
| Stop mismatch, still onboard | `flag_stop_mismatch` with `still_onboard=true` before replying | Urgent alert, critical `stop_boarding` issue, feedback `stop_confirmed=false`, ops home urgent strip. |
| Stop mismatch, safe elsewhere | `flag_stop_mismatch` with `still_onboard=false` | Warning (not urgent) alert, high issue, ops still sees it on the trip and issue queue. |
| Safety / medical | `flag_safety` immediately with the passenger's words | Urgent safety alert, critical safety issue, `reached_safely=false`. |
| Late-night safe arrival | `get_trip_context` returns `late_night=true`, `ask_safety=true`; agent asks “Have you reached safely?” then `record_feedback` with `reached_safely=true` | Safety question in transcript; no alert; feedback records the safe answer. |
| Late-night unsafe | Same context, then `flag_safety` | Urgent safety alert and critical issue; no automated emergency handling. |
| Agent misses `record_feedback` | Webhook `completed` with Bolna `extracted_data` | Post-call extraction saves feedback with source `fallback`; explicit stop/safety fields also create the matching issue and alert; the full terminal payload is stored gzip-compressed. If no structured data exists, a conservative "N out of 5" transcript fallback saves only the rating and summary. |
| Agent misses a flag tool | Webhook `completed` with explicit `stop_confirmed`, `reported_stop_name`, `still_onboard`, `reached_safely` or `issue_category` | Post-call extraction creates/updates one issue and the stop-mismatch or safety alert. It never infers an urgent alert from free text. |
| Duplicate webhook | Same status posted twice | Second call returns `duplicate=true`; attempt stays terminal; no duplicate feedback or alert. |
| Out-of-order status | `in-progress` after `completed` | Terminal state is not regressed. |
| One retry after no answer | First `no-answer` webhook | Job returns to `scheduled` at +10 minutes; second attempt is created only after the retry is due. |
| No answer twice | Second `no-answer` webhook | Job `no_answer`, no third attempt. |
| Kill switch | Pause calls while jobs are scheduled/queued | Jobs cancelled; a call already dialing is not hung up; new arrivals queue nothing. |
| Synthetic or de-allowlisted number | A scheduled job for a non-tester or a number removed from the allowlist | Worker cancels the job before dialling; no provider request. |
| Demo-mode number lock | `DEMO_MODE=true` with a different allowlisted number | Worker and provider both refuse; only `TEST_PHONE_NUMBER` can be dialled. |

Run the live-path suite:

```bash
cd apps/api
python -m pytest tests/test_live_path.py -q
```

Run the full suite:

```bash
python -m pytest -q
```

## Post-call webhook storage

Every terminal webhook is stored as one gzip-compressed BLOB in
`stored_webhooks`. The row records the raw size, compressed size, SHA-256,
status and call attempt. Only `completed`, `no_answer`, `failed` and `declined`
are stored by default; `WEBHOOK_PAYLOAD_STATUSES` changes that.

Inspect a payload without loading raw JSON on every attempt row:

```bash
cd apps/api
python ../../scripts/inspect_webhook.py --attempt att_...
python ../../scripts/inspect_webhook.py --list
```

The stored payload contains the full transcript and passenger context. Treat it
as private pilot data and do not paste it into a public issue.

## Adding a new case

1. Add the row to the table above.
2. If it is a seeded ops case, add a `DemoCallSpec` to `ops_demo.py` and keep
   the `ToolEvent` rows in sync with the tool contract.
3. If it is a live case, add a test to `test_live_path.py` using the tool
   endpoints and a webhook payload, not a real call.
4. Never add a real phone number, agent ID, API key or token to seed data,
   docs or tests.
