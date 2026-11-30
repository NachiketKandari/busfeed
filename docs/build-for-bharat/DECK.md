# BusFeed · Build for Bharat Round 2 deck

14 slides. Under 30 pages, well under 10 MB. Text is what gets read; the PDF
generator in this folder renders exactly this copy.

**Theme:** Public infrastructure and civic services
**One-liner:** BusFeed is the voice layer for Indian bus operations — one tap
from the conductor, and every rider gets a call in their own language.

> Numbers marked **[confirm]** are assumptions to validate before you export the
> PDF. Do not present an assumption as a measured fact. If you cannot confirm
> one, keep the arithmetic and label it "assumption".

---

## 1 · Title

**BusFeed**
Voice-first operations for Indian bus travel.

Build for Bharat · Round 2 · Nachiket Kanadari
*Theme: Public infrastructure and civic services*

**Notes:** One sentence, then straight to the problem. Do not open with a stack
diagram.

---

## 2 · The problem

A bus leaves Pune for Mumbai with ten riders and nine stops.

- **The conductor coordinates by shouting.** Who gets off where lives in his
  head, a paper manifest, or a WhatsApp thread.
- **The rider has no signal that their stop is next.** They miss it, or they
  stand up two stops early.
- **Ops finds out after the complaint.** No record of which stop was called,
  who was told, or what the rider said.

**Notes:** This is the everyday failure, not a market statistic. Keep it
concrete: one bus, one route, one missed stop.

---

## 3 · Who we build for

| Person | What they do today | What they need |
| --- | --- | --- |
| **Conductor** | Shouts stop names, checks a paper list | To record what happened in seconds, hands free |
| **Ops controller** | Phones riders, answers complaints | One screen with the trip, the calls and the exceptions |
| **Rider** | Guesses, asks a neighbour, fills a form nobody reads | A phone call in their language at the right moment |
| **Owner** | Sees complaints, not operations; hears about problems last | A number that goes down: missed stops, repeat calls, refunds |

**Notes:** The conductor is the end user who speaks. The rider is the end user
who answers. Neither installs an app.

---

## 4 · The solution: one loop

1. **The conductor speaks.** "Talegaon reached." The stop is marked.
2. **BusFeed queues a call** for every rider whose destination is that stop.
3. **The rider answers** and talks, in Hindi, Marathi or Hinglish — no app, no
   form, no smartphone required.
4. **Ops sees the result** — the call, the rating, the issue, and an audit trail.

**Notes:** Say "one loop" and stop. This is the whole product.

---

## 5 · Voice-first, concretely

**Spoken**
- Stop arrival ("पहुंच गए")
- Alerts ("AC काम नहीं कर रही")
- Exception notes
- The entire rider conversation

**Still tapped**
- Choosing a trip
- Correcting a mistake
- Confirming an action the machine is unsure about

**Why this split:** a conductor on a moving bus gets one hand and no screen
attention. Voice where he is moving; touch where he is deciding.

**Notes:** This slide is the answer to "is it really voice-first?" Be honest
about the split; it reads as product judgement, not a gap.

---

## 6 · What is built today

- Route → bus trip → passenger manifest, on SQLite or Turso
- Scheduling, trip status, rider add, call-now, undo-last-arrival
- Conductor mobile view with voice arrival, voice alerts and voice notes
- Outbound call worker with retries and a kill switch
- Post-call feedback, issues, alerts and a per-trip audit log
- Call recording and transcript on the same page
- Sarvam STT (auto-detect) with Deepgram Hindi fallback
- `docker compose up`, no keys, seeded Pune → Mumbai trip
- 125 API tests, typed web build, CI

**Notes:** Say "working prototype, one flow end to end". Do not call it a
platform.

---

## 7 · The demo

Three screens, one flow:

`Voice in` → `Calls out` → `Ops sees it`

*Screenshots from the running prototype: the Add alert sheet on the Speak tab,
the trip call coverage, and the ops home.*

**Notes:** Put the video link here if the deck is read without the video.

---

## 8 · Why now

- **Indic speech recognition became usable.** Models now handle code-switched
  Hindi and Marathi at a quality that did not exist two years ago.
- **Outbound calling is an API.** No telephony team, no hardware, per-minute
  pricing.
- **Bus ops are already digital at the edge.** WhatsApp manifests and UPI
  payments mean the operator has a smartphone and a number for every rider.

**Notes:** No invented market CAGR. These are capability shifts you can defend.
Closing line: *"The hard part is not the model. It is earning the conductor's
trust on a moving bus."*

---

## 9 · Market

Bottom-up, because top-down bus counts are noisy.

**Beachhead (year 1)**
15 operators × 30 buses = 450 buses
× ₹750/bus/month = **₹3.4 L MRR ≈ ₹40 L ARR** **[confirm price]**

**Serviceable**
~40,000 private intercity buses **[confirm]** × ₹9,000/yr = **₹36 Cr**

**Total**
~1.5 M registered buses, ~60% commercial **[confirm]** × ₹9,000/yr = **₹810 Cr**

**Notes:** The arithmetic is the point. If the top-down number is challenged,
fall back to the beachhead: 450 buses is a business.

---

## 10 · Business model

- **₹500–1,000 per bus per month**, billed to the operator.
- Alternative: **₹3 per connected call**, for operators who prefer usage.
- Trial: 30 days free on one route; convert on measured missed-stop reduction.
- No rider charges. The rider is the beneficiary, not the customer.

**Notes:** A per-bus price is easier to sell than a per-call price, and it does
not punish the operator for calling more riders.

---

## 11 · Go-to-market

**Beachhead:** one intercity operator on Pune → Mumbai, 20–30 buses, one route,
one conductor cohort.

**Buyer:** the owner or ops head, not IT. The pitch is a complaint number, not a
dashboard.

**Channels**
1. Operator associations and route-level word of mouth.
2. Bus body builders and agents who already sell to operators.
3. Aggregator partner ecosystem later — not in year one.

**90-day launch plan**
- Weeks 1–4: 3 operators, instrument connect rate and missed-stop reports.
- Weeks 5–8: price test, conductor onboarding in one shift.
- Weeks 9–12: case study, 10 paid routes.

**Notes:** The launch plan is deliberately small. One route that works beats ten
that are "onboarded". Say what you are not doing: a rider app, demand
aggregation, a consumer brand.

---

## 12 · Third-party dependencies and risk

| Dependency | Role | Cost model | Main risk | Mitigation |
| --- | --- | --- | --- | --- |
| **Bolna** | Outbound calls, agent orchestration | Per minute **[confirm rate]** | Credits, account approval, Indian number compliance | Provider abstraction; mock provider is the default; second vendor can be added |
| **Sarvam** | Indic speech-to-text | Per audio second **[confirm]** | Key outage, rate limits | Deepgram fallback; Type tab always available |
| **Deepgram** | Hindi fallback STT | Per minute **[confirm]** | Weaker on heavy code-switching | Used only as fallback; transcript is editable |
| **Turso** | Hosted SQLite | Free tier, then usage | Quota or region latency | Compose defaults to local SQLite |
| **Cloudflare Tunnel** | Public webhook path | Free | Quick tunnels change hostname | Named tunnel in production |
| **Telephony regulation** | Legal calling in India | Compliance cost | DLT/TRAI rules for commercial calls | Consent is captured by booking; explicit opt-out is terminal |

**No LLM sits in the critical path.** Intent matching is deterministic, so cost
per trip is predictable and the demo works offline.

**Notes:** Name the risk before the judge does. The DLT/TRAI point is the one
that kills naive voice startups in India.

---

## 13 · What could go wrong

- **Operators do not answer unknown numbers.** Mitigation: operator-branded
  caller ID, a short callback window, one retry only.
- **Conductors will not speak into a phone in a moving bus.** Mitigation: one
  button, one phrase, and the tap still works.
- **STT fails on a noisy bus.** Mitigation: Type tab, editable transcript,
  no silent failure.
- **Data protection.** Phone numbers are masked in the UI; audio is discarded
  after transcription; only the transcript is stored.

**Notes:** This slide is credibility. Do not skip it to save a page.

---

## 14 · Roadmap and ask

**Next 90 days**
- Voice arrival in the conductor flow (in progress)
- Live Bolna calls on a named tunnel
- Route-level ETA for riders
- Operator dashboard: missed-stop rate, connect rate, issue trends

**Round 3**
- 3 paying operators, 10 routes, one published case study.

**Team:** Nachiket Kanadari, solo — product and engineering.

**Ask:** intros to intercity operators in Maharashtra and Karnataka.

**Notes:** End on the ask, not on the architecture. The line to say out loud:
*"The Round 3 milestone is not a new feature. It is one operator paying for a
route that works."*
