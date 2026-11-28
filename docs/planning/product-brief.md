# BusFeed — product brief v0.1

> Draft for review. Decisions marked **locked** come from your answers. Everything under **open** still needs a decision before design or build.

## 1. One line

BusFeed calls passengers minutes after they deboard and turns the conversation into structured feedback and actionable issues for the operator.

It is not a generic survey tool. The product is the **timely feedback moment** and the **issue record** that follows it.

## 2. Users

**Primary: operations lead**
- Owns the feedback programme and service quality.
- Reviews feedback, triages issues, assigns an owner, records the action taken and closes the issue.
- Needs evidence: the call, the passenger, the trip and the stop.

**Secondary: conductor**
- Uses a deliberately small mobile view during the trip.
- Marks stop arrival.
- Flags exceptions such as “passenger did not get off” or “wrong stop”.
- Receives stop-mismatch flags from passenger calls.

**Not in the clean subset:** support agent, admin, multi-tenant operator, public visitor.

## 3. Core loop

1. A trip has a route, stop sequence, passenger manifest and a conductor.
2. Conductor reaches a stop and taps **“Reached [stop]”**.
3. Conductor can add an exception: passenger did not get off, wrong stop, or another operational note.
4. BusFeed matches passengers whose destination is that stop and who have consented.
5. A live call is queued for **8 minutes after arrival**.
6. If there is no answer, one retry is made **10 minutes later**.
7. The agent confirms the stop, asks for an overall rating, asks what went well or wrong, captures one issue with a category, and offers a callback when needed.
8. Between **21:00 and 07:00**, the agent also asks a safety question: **“Have you reached safely?”**
9. If the passenger says they did not get off at the marked stop, BusFeed creates a **stop-mismatch flag** for the conductor and the ops queue. If they say they are still on the bus, the flag is urgent.
10. Feedback and issues appear in the ops workspace. The ops lead assigns an owner, records the action note and closes the issue.

## 4. Locked decisions

- **Product centre:** feedback and issue capture at deboarding, not a generic complaint-resolution tool.
- **Primary user:** operations lead.
- **Second role:** conductor.
- **Trigger:** conductor marks arrival, with exceptions.
- **Matching:** manifest destination stop.
- **Manifest:** a realistic 8–12 passenger manifest, with **1–3 labelled real testers**. Only allowlisted testers are dialled; synthetic passengers are visible but never called.
- **Call timing:** auto after 8 minutes; one retry after 10 more minutes.
- **Call shape:** adaptive 90-second conversation, not a seven-question survey.
- **Call contents:** confirm stop, overall rating, what went well/wrong, one issue with category, optional callback.
- **Late-night:** calls allowed 24/7; add the safety question between 21:00 and 07:00.
- **Conductor exceptions:** passenger did not get off, stop changed/skipped, safety/medical issue, other note.
- **Mismatch alert:** live in-app flag on the conductor’s current trip plus trip history.
- **Issue closure:** owner + action note.
- **Issue ownership:** assign to self in the clean subset.
- **Issue taxonomy:** safety, punctuality, cleanliness, staff, stop/boarding, bus condition, other.
- **Live languages:** Hinglish, English and Marathi. Marathi goes live only after a quality test; otherwise fall back to Hindi with disclosure.
- **Exposure:** one responsive web app, local/private clean subset. Desktop ops pages, mobile conductor pages, route-based roles. No separate conductor app and no auth system in this slice.
- **Host:** named Cloudflare Tunnel for stable Bolna tool/webhook URLs.
- **Voice path:** live-first with Bolna, tested against the allowlisted numbers.
- **Tester consent:** no consent workflow in the clean subset. Internal testers only, manually approved and kept on a private allowlist.
- **Safety escalation:** urgent flag to conductor and ops; the ops lead gets a prominent “call passenger” action. No automated emergency handling.

## 5. Clean subset scope

### Must have

- One responsive web app: desktop ops pages and mobile conductor pages.
- One seeded route and trip with a stop sequence and a realistic manifest.
- Conductor mobile view: current trip, stops, manifest, mark arrival, exception flags, mismatch alerts.
- Ops view: attention queue, call evidence, issue detail, assignment, action note, resolve.
- Live Bolna call triggered by stop arrival, with 8-minute delay and one retry.
- Private test-number allowlist; no calls to synthetic numbers.
- Stop confirmation in the call and mismatch flagging.
- Late-night safety question and safety flag.
- One adaptive call script in Hinglish, English and Marathi (with live quality verified before claiming parity).
- Minimal feedback object: overall rating, issue category, issue text, stop confirmed, safety answer, callback requested.
- Issue categories: safety, punctuality, cleanliness, staff, stop/boarding, bus condition, other.
- Local/private access only; no public dashboard, no public live-call form, no public reset/backfill.
- A real queue/scheduler that can be observed, retried and stopped.
- A stable public HTTPS endpoint for Bolna tools and webhook.

### Should have

- A visible call timeline: queued → ringing → in progress → completed / no answer / failed.
- Manual retry and cancel controls for the ops lead.
- A “why was this passenger called?” explanation on the call record.
- Conductor flag acknowledgement.
- Basic pilot metrics: calls attempted, completed, feedback captured, issues opened, issues closed, mismatch flags.
- A kill switch that stops new calls immediately.

### Cut from the clean subset

- Public live-call form.
- Public demo reset/backfill.
- Campaign calling-window/retry/cap editor.
- Question editor.
- Seven-category rating survey.
- Passenger directory as a top-level page.
- Recording player and recording URL.
- Fake tool latencies and fabricated agent events.
- Multi-vertical, billing and pricing copy.
- Public tunnel dashboard.
- Multi-tenant auth, roles and onboarding.
- CSV/booking import in the first build.
- WhatsApp/SMS follow-up.
- Full complaint CRM and SLA engine.

## 6. Out of scope

- Real booking-system integration.
- Production consent/DND/retention compliance.
- Multi-operator tenancy.
- Public self-serve signup.
- Billing.
- Native mobile app.
- Recording storage/retention.
- Complex analytics warehouse.
- A full campaign engine beyond the single pilot trip.

## 7. Data we need

### New or reshaped entities

- **Trip** — one bus run: route, service, conductor, date, status.
- **TripStop** — ordered stops, scheduled and actual arrival.
- **ManifestPassenger** — passenger, seat, destination stop, phone, consent, live-test allowlist.
- **StopEvent** — arrival, exception type, note, conductor, timestamp.
- **Call** — linked to trip, stop and manifest passenger.
- **Feedback** — overall rating, stop confirmation, late-night safety answer, free-text note.
- **Issue** — category, severity, description, owner, status, resolution note, source call.
- **StopMismatch** — passenger, marked stop, reported stop, still-onboard flag, conductor/ops status.
- **CallJob** — scheduled call, due time, attempt, status, retry time, last error.

### Removed or ignored in the clean subset

- Seven fixed rating columns.
- Question table/editor.
- Campaign window/retry/cap fields until the pilot engine is real.
- Provider payload duplication.
- Fake agent events.

## 8. Metrics for the pilot

- Calls queued / attempted / completed.
- Time from stop arrival to call attempt.
- Feedback capture rate.
- Issues opened per trip and per 100 calls.
- Issues closed with owner + note.
- Stop-mismatch flags.
- Late-night safety checks and escalations.
- Cost per completed conversation.

## 9. Open decisions

Only external setup and quality gates remain:

1. **Testers:** who are the 1–3 live test passengers, and which stops are they on?
2. **Cloudflare:** which domain/hostname will the named tunnel use?
3. **Marathi quality:** which live test call proves the Marathi STT/TTS path is good enough?
4. **Safety contact:** who does the ops lead call if a passenger says they have not reached safely? Is there an on-call number?
5. **Pilot duration:** how many trips/days before we review whether the loop is working?

## 10. First build slice after approval

Only after the open decisions:

1. Reshape trip/stop/manifest and feedback/issue data.
2. Build the conductor stop-arrival and exception flow.
3. Build the call-job scheduler with the 8-minute delay and one retry.
4. Wire the live Bolna agent to the new trigger and adaptive script.
5. Build the ops attention queue and issue resolution.
6. Add stop-mismatch and late-night safety flags.
7. Remove the obsolete campaign/question/public-live surfaces.
8. Add tests for the trigger, retry, consent, mismatch and resolution.
