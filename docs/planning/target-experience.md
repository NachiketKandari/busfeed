# BusFeed — target experience v0.1

> Draft for review. This is the screen and flow plan for the clean subset. No implementation yet.
> The product centre is feedback capture at deboarding and the issues that follow.

## 1. Experience principles

1. **One job per screen.** The ops home is an attention surface, not a pitch dashboard.
2. **Evidence first.** Every issue opens into the call, passenger, trip and stop that produced it.
3. **No fake operational state.** No hardcoded campaign status, coverage, engine readiness or “OK” tool events.
4. **The conductor UI is a tool, not a mini admin portal.** Large targets, few choices, usable one-handed.
5. **Mobile and desktop are the same product.** Ops is desktop-first; conductor is mobile-first.
6. **Only the live path is shown as live.** Synthetic passengers are labelled; only allowlisted testers can be called.

## 2. Route map

| Route | Layout | Purpose |
|---|---|---|
| `/` | Desktop | Ops home: urgent flags, attention queue, today’s trips, recent feedback |
| `/feedback` | Desktop | All captured conversations; filter by trip, stop, language, rating, issue |
| `/feedback/[id]` | Desktop | One call: transcript, feedback, issue, stop confirmation, safety answer, trip context |
| `/issues` | Desktop | Actionable issue queue; filters by status, severity, category, trip |
| `/issues/[id]` | Desktop | Issue evidence, owner, action note, resolve/reopen |
| `/trips` | Desktop | Today’s and recent trips, progress and call coverage |
| `/trips/[id]` | Desktop | Route timeline, stop arrivals, manifest, calls and flags |
| `/conductor` | Mobile | Current trip, next stop, mark arrival, exceptions, alerts |
| `/conductor/trips/[id]` | Mobile | Stop list, manifest counts, arrival history, flags |
| `/lab` | Desktop | Hidden demo/QA: simulator, one live test, seed reset, integration health |
| `/settings` | Desktop | Pilot controls: pause calls, allowlist status, host/agent health |

Primary nav: **Home · Feedback · Issues · Trips**. A small “Conductor view” link opens the mobile route. `/lab` and `/settings` live behind a secondary menu, not primary navigation.

## 3. Ops home

Purpose: “What needs my attention right now?”

Modules, in order:

1. **Urgent strip** — safety flags and stop mismatches that need acknowledgement. Hidden when zero.
2. **Attention queue** — open issues, safety first, then stop mismatches, then newest. Each row shows passenger, trip/stop, category, severity, age, owner.
3. **Today’s trips** — route, conductor, current stop, calls queued/completed, issues opened.
4. **Recent feedback** — latest calls with rating, one-line note, stop and language. Not a duplicate full call table.

No marketing hero, no campaign card, no fake coverage percentage, no four-KPI wall.

## 4. Feedback

Purpose: “What did passengers actually say?”

- List: time, passenger, trip/stop, language, overall rating, issue category, status, stop confirmed.
- Search by passenger or trip.
- Filters: date, trip, stop, language, rating, issue/no issue.
- Row opens `/feedback/[id]`.
- Empty state distinguishes “no calls yet” from “no matches”.

Feedback detail:

- Header: passenger, trip, stop, time, call status, language.
- Stop confirmation: “Confirmed Wakad” or “Reported deboarded later at [stop]”.
- Late-night safety answer, if asked.
- Overall rating and free-text feedback.
- Issue card if one was created, with link to `/issues/[id]`.
- Transcript with speaker turns.
- Call timeline: queued, ringing, in progress, completed/no answer/failed; attempts.
- No recording player in the clean subset.

## 5. Issues

Purpose: “What are we doing about it?”

Queue columns: issue, passenger, trip/stop, category, severity, owner, age, status.

Filters: open / in review / resolved, severity, category, trip.

Issue detail:

- Issue summary: category, severity, source, created time, status.
- Passenger and trip context: name, seat, route, stop, conductor.
- Call evidence: rating, transcript excerpt, stop confirmation, safety answer. Link to full feedback.
- Resolution panel:
  - owner: “You” by default;
  - action note: required to resolve;
  - status: open → in review → resolved;
  - resolve/reopen.
- Stop mismatch panel when applicable: marked stop, reported stop, still-onboard flag.
- Safety panel when applicable: answer, time, urgent flag, “Call passenger” action.

No SLA engine, no team assignment, no notification integration in this slice.

## 6. Trips

Purpose: “What is happening on the bus, stop by stop?”

Trips list: route, service, conductor, date, current/next stop, stops completed, calls queued/completed, issues opened.

Trip detail:

- Trip header: route, service, bus, conductor, date, status.
- Route timeline: each stop with scheduled/actual arrival, passengers destined, calls queued/completed, exceptions, mismatch flags.
- Manifest table: seat, passenger, destination, language, call status, live-tester badge. Phone masked.
- Rider information needed for call follow-up: name, seat, destination, language, masked phone, call status.
- Conductor exceptions and conductor-created alerts per stop.
- “Open conductor view” link for the same trip.

## 7. Conductor

Purpose: “Mark the stop and keep moving.”

Current trip screen:

- Trip header: route, service, bus, conductor.
- Next stop card with a large **“Reached [stop]”** button.
- After tapping: confirmation showing matched passengers, queued calls, delay (“calls in 8 min”).
- Stop list with arrived/pending states.
- Exception button opens four choices: passenger did not get off, stop changed/skipped, safety/medical issue, other note.
- **Add alert** action for the conductor: safety/medical, operational, passenger issue, other. Alerts go to the ops queue; safety alerts are urgent.
- Flags section: live stop-mismatch and safety alerts. Each flag has passenger seat/name, marked vs reported stop, time, and an acknowledge action.
- Manifest sheet: counts by destination; passenger names/seats only where needed. No phone numbers.

No analytics, no campaign settings, no call transcripts on the conductor view.

## 8. Lab and settings

`/lab` is not part of the operator product:

- Simulator for QA/demo.
- One live test action to the configured allowlisted number.
- Seed/reset control (private, local).
- Agent/tool/webhook health.

`/settings` is deliberately small:

- Pause all calls (kill switch).
- Allowlist status, masked numbers.
- Named tunnel/agent/webhook health.
- No campaign editor, no question editor, no fake guardrail copy.

## 9. Core flows

### A. Normal deboarding

1. Conductor opens current trip.
2. Taps “Reached Wakad”.
3. BusFeed matches manifest passengers for Wakad.
4. Call jobs are queued for +8 minutes.
5. Passenger receives call; agent confirms Wakad.
6. Feedback and optional issue are saved.
7. Issue appears in ops queue; ops assigns self, adds note, resolves.

### B. Stop mismatch

1. Passenger says they did not get off at the marked stop.
2. Agent asks which stop they got off at, and whether they are still on the bus.
3. BusFeed creates a mismatch flag with urgent state if still onboard.
4. Conductor sees a live in-app alert; ops sees it in the urgent strip.
5. Ops can call the passenger; conductor can acknowledge.

### C. Late-night safety

1. Stop arrival is between 21:00 and 07:00.
2. Call is still placed after 8 minutes.
3. Agent asks the normal feedback questions plus “Have you reached safely?”
4. “No” or “still on the bus” creates an urgent safety flag for conductor and ops.
5. Ops gets a prominent call action; no automated emergency dispatch.

### D. No answer

1. First call fails or is unanswered.
2. One retry is scheduled after 10 minutes.
3. After the retry, the call is marked no-answer and appears in feedback/trip history.
4. No further automatic attempts in the clean subset.

## 10. Global states

- Route-level loading skeletons, not blank pages.
- Error boundary with retry, no Docker/localhost instructions in the product.
- Empty states distinguish no data from no filter matches.
- URL-synced filters.
- Accessible tables or card equivalents on mobile.
- Visible “synthetic” and “live tester” labels wherever they matter.
- No fabricated status or latency.

## 11. Deliberate omissions

- No public dashboard or public live-call form.
- No auth/tenant system in the clean subset; role separation is route-based only.
- No recording player.
- No campaign window/cap/retry editor.
- No question editor.
- No passenger directory as a top-level page.
- No CSV/booking import yet.
- No WhatsApp/SMS follow-up.
- No billing or multi-vertical copy.

## 12. Questions for review

1. Does the conductor need passenger names, or are seat numbers plus destination enough?
2. Should `/feedback` and `/issues` be separate nav items, or one combined “Conversations & issues” screen?
3. Should the ops home show recent feedback, or only the attention queue and trips?
4. Is “assign to self” enough for the demo, or should the issue detail show a disabled “assign” control to signal the future workflow?
5. Should the conductor flag acknowledgement be a simple checkbox, or require a short note?
