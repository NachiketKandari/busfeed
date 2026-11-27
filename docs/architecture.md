# BusFeed — proposed architecture

> Status: proposal for the Round 2 prototype. No integration below is considered configured until its credentials and a real test call are verified.

## 1. Context

Bus operators finish thousands of journeys every day but hear from only a small, self-selected group of passengers. Forms and app notifications arrive too late and are easy to ignore. BusFeed closes that loop with a short, proactive voice conversation after the journey and turns the result into structured, actionable feedback.

The first market is intercity bus operators in India. The prototype uses one fictional operator, **Sahyadri Roadways**, and synthetic passengers and journeys. Other verticals are a later expansion, not a Round 2 feature.

## 2. Product thesis

- **Trigger:** a completed journey is a clear, timely moment to ask.
- **Interface:** a two-minute phone call removes the friction of apps and forms.
- **Language:** English, Hindi and Marathi, including natural code-switching.
- **Output:** structured ratings, complaints and summaries — not just a recording.
- **Closed loop:** urgent complaints become assignments, not dashboard decoration.

## 3. Prototype scope

### Included

- Operator overview with call, response, completion, rating and complaint metrics.
- Journey and passenger browsing with consent and opt-out state.
- One post-journey campaign with configurable calling window, retries and questions.
- An interactive mock call that runs the real conversation state machine and writes a real database record.
- Call detail with transcript, ratings, summary, complaint and agent tool trace.
- FastAPI agent tools for journey context, FAQ lookup, feedback capture and complaint escalation.
- Bolna end-of-call webhook with schema validation and idempotency.
- Live Bolna adapter behind environment flags, with safe "not configured" states.
- Docker Compose startup with no external credentials.

### Deliberately excluded

- Authentication and role management (demo workspace only; mock data only).
- Billing, subscriptions and multi-tenant onboarding.
- Real booking-system integrations.
- Real SMS, WhatsApp or email follow-up.
- Generic industry templates or a no-code campaign builder.
- Production-grade call recording storage and retention.

These are roadmap items. The code should make them possible without making the prototype vague.

## 4. Demo story

1. The operator opens the overview and sees 84 eligible journeys, 52 completed calls, a 62% response rate and an open safety complaint.
2. They open a completed Pune → Mumbai journey and start a test call.
3. The agent introduces itself as Priya, an AI assistant from Sahyadri Roadways, and switches to Hindi after the passenger replies in Hindi.
4. The passenger gives an overall rating, rates cleanliness and punctuality, and reports a 25-minute delay with no communication.
5. The agent asks a follow-up, offers a support callback and captures the complaint.
6. The call ends with a summary and confirmation.
7. The dashboard now shows the new call, the structured ratings and an open complaint. The same records would have arrived from a real Bolna webhook.

## 5. System architecture

```text
┌──────────────────────────┐
│ Next.js admin dashboard  │  public :3000
│ App Router + TypeScript  │
└────────────┬─────────────┘
             │ /backend/* (server-side rewrite)
┌────────────▼─────────────┐
│ FastAPI service          │  internal :8000
│ business logic + tools   │
├────────────┬─────────────┤
│ Mock voice │ Bolna       │  adapter selected by CALL_MODE
│ engine     │ adapter     │
└────────────┬─────────────┘
             │ SQLAlchemy
┌────────────▼─────────────┐
│ PostgreSQL / Supabase    │  internal :5432
│ seeded demo data         │
└──────────────────────────┘
```

Only port 3000 is published by Docker Compose. The API and database stay on the internal network. Next.js proxies `/backend/*` to FastAPI, so the browser needs one origin and there is no CORS configuration to get wrong.

### Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js dashboard
│   └── api/                    # FastAPI app, models, services, tests
├── integrations/
│   └── bolna/                  # agent prompt, tool schema, sync notes
├── docs/
├── docker-compose.yml
├── .env.example
└── README.md
```

### Technology choices

- **Next.js + TypeScript:** dashboard, forms, call simulator UI and server-side API proxy.
- **FastAPI + SQLAlchemy 2:** typed endpoints, Pydantic validation, portable tests.
- **PostgreSQL:** one schema for local Docker and hosted Supabase. `DATABASE_URL` is the only switch.
- **Bolna:** live outbound calls, multilingual voice orchestration, transcript and webhook.
- **Docker Compose:** `web`, `api` and `db`; one command; no `.env` required.

## 6. Data model

| Entity | Purpose |
| --- | --- |
| `companies` | Operator profile, support details, timezone and brand name. |
| `passengers` | Name, E.164 phone, preferred language, consent and opt-out state. |
| `journeys` | Route, service, scheduled/actual times, delay, bus, seat and completion. |
| `campaigns` | Status, calling window, retry policy, languages and daily cap. |
| `campaign_questions` | Ordered question set with English/Hindi/Marathi labels. |
| `calls` | Provider, provider execution ID, mode, status, language, duration, summary and cost. |
| `call_turns` | Ordered transcript turns with speaker and language. |
| `feedback` | Overall rating and ratings for cleanliness, safety, punctuality, bus condition, stops and staff. |
| `complaints` | Category, severity, description, follow-up request and resolution state. |
| `faqs` | Company-specific answers with keyword search terms. |
| `agent_events` | Tool name, request, response and latency for the demo trace. |
| `webhook_events` | Provider event ID and processed state for idempotency. |

Synthetic numbers use reserved/documentation-style ranges and are never dialled in mock mode. IDs are stable strings such as `jny_1042` so the seeded data is easy to inspect.

## 7. Voice conversation design

### Opening

> "Hi, this is Priya, an AI assistant calling on behalf of Sahyadri Roadways. Thank you for travelling with us. Could I take two minutes to understand your experience?"

The AI disclosure is intentional. The agent should not pretend to be a human.

### Flow

1. Retrieve journey and passenger context through `get_journey_context`.
2. Ask for an overall rating from 1–5.
3. Capture cleanliness, safety, punctuality, bus condition, stops and driver/conductor behaviour.
4. If any score is low or a complaint is mentioned, ask what happened and whether the passenger wants a callback.
5. Answer company questions using `lookup_faq`.
6. Summarise the feedback, confirm complaints and end politely.
7. Persist structured feedback and the transcript.

Passengers can decline, skip a question or end the call at any point. An opt-out is stored immediately and suppresses future calls.

### Language and error handling

- Support English, Hindi and Marathi. Allow code-switching rather than forcing a single language.
- Start in the passenger's preferred language when known.
- On unclear audio or ratings: ask once for repetition or confirmation; never guess silently.
- On background noise: "Sorry, I didn't catch that. Could you say it once more?"
- On low confidence: "Just to confirm, you said four out of five?"
- Keep the happy path near two minutes; do not loop through unanswered questions.

## 8. Mock mode and live Bolna

### Mock mode (default, no keys)

- A deterministic conversation engine implements the same states and tool calls as the live agent.
- The dashboard's test-call screen provides quick replies plus typed input, and optional browser speech synthesis.
- It is labelled **Simulated call**; it never claims to be a real Bolna call.
- On completion it writes a normal call, transcript, feedback and complaint record.
- This is the judge path: `docker compose up --build` must work with no `.env`.

### Live mode (opt-in)

Required environment variables:

```text
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...
AGENT_TOOL_TOKEN=...
BOLNA_WEBHOOK_TOKEN=...
API_PUBLIC_URL=https://...        # public FastAPI/Next proxy URL
TEST_PHONE_NUMBER=+91...          # only for an explicit test call
```

The FastAPI Bolna adapter calls `POST https://api.bolna.ai/call` with the agent ID, E.164 recipient, journey metadata and `call_id`. The agent uses the public tool endpoints and Bolna sends execution updates to the webhook.

Live calls enforce:

- consent and opt-out state;
- an IST calling window;
- maximum attempts per journey;
- an explicit test number for demo calls;
- a clear "Bolna not configured" error instead of a fake success.

### Bolna MCP

The Bolna MCP server is remote at `https://mcp.bolna.ai/api/mcp` and requires a Bolna API key. It is not connected in the current environment. When access is available, use it to:

1. Create or update the BusFeed agent.
2. Attach the tool endpoints and the webhook URL.
3. Read back the agent config and verify the settings.
4. Place one consented test call to a real test number.
5. Read the execution and compare the transcript with the dashboard record.

Until that is done, Bolna must be described as **unverified**, not working.

## 9. API surface

### Dashboard

```text
GET  /api/health
GET  /api/overview
GET  /api/journeys
GET  /api/journeys/{journey_id}
GET  /api/passengers
GET  /api/passengers/{passenger_id}
GET  /api/calls
GET  /api/calls/{call_id}
GET  /api/campaigns
PATCH /api/campaigns/{campaign_id}
GET  /api/questions
PUT  /api/questions
GET  /api/integrations/status
POST /api/demo/reset
```

### Call initiation and simulator

```text
POST /api/journeys/{journey_id}/call
POST /api/simulator/sessions
POST /api/simulator/sessions/{session_id}/turns
```

### Agent tools (shared by mock engine and Bolna)

```text
POST /api/agent/tools/journey-context
POST /api/agent/tools/faq
POST /api/agent/tools/record-feedback
POST /api/agent/tools/flag-complaint
```

Agent tool requests require a shared token when `AGENT_TOOL_TOKEN` is configured. Responses are typed and never include secrets.

### Bolna webhook

```text
POST /api/webhooks/bolna
```

- Validate JSON with Pydantic.
- Verify the configured shared-secret header using a constant-time comparison.
- Optionally allowlist Bolna's documented source IPs.
- Upsert by provider execution ID so retries are safe.
- Handle interim statuses and only finalise on `completed` or a hard failure.
- Persist the transcript, duration, recording URL (if present), cost and extracted data.

## 10. Security, privacy and consent

- Use synthetic passenger data in the public demo. No real phone numbers are seeded.
- Store consent and opt-out state; never call an opted-out passenger.
- Enforce calling hours and attempt limits in the backend, not only the UI.
- Disclose that the caller is an AI assistant.
- Provide a human callback path for safety, harassment or unresolved complaints.
- Never ship secrets to the browser.
- Keep `.env` out of Git; commit only `.env.example`.
- Treat webhook payloads as untrusted input.
- The prototype has no admin authentication because it contains only mock data and is not a production deployment. This must not be reused for real passenger data without auth.

## 11. Docker and local development

Target:

```bash
docker compose up --build
# http://localhost:3000
```

Compose services:

- `db`: Postgres 16, internal only, healthcheck.
- `api`: FastAPI, waits for `db`, seeds demo data, internal only.
- `web`: Next.js standalone build, published on `3000:3000`, waits for `api`.

The database uses local trust authentication only inside the private Compose network. No password or external key is required. To use Supabase, point `DATABASE_URL` at the Supabase Postgres connection string; the schema is standard Postgres.

For local development without Docker, the API can use SQLite and the web app can point at `http://localhost:8000`. Tests run against SQLite for speed; the containerised smoke test uses Postgres.

## 12. Metrics

Product:

- eligible journeys vs calls attempted;
- answer rate;
- feedback completion rate among answered calls;
- average overall rating;
- complaint rate and open complaint count;
- opt-out rate.

Pilot targets from the concept note: at least a 40% answer rate and 60% completion among answered calls.

Engineering:

- tool latency and failure rate;
- webhook processing success and duplicate suppression;
- live call cost per completed feedback.

## 13. Open decisions

1. **Bolna access** — provide a Bolna key to enable MCP configuration and a real test call, or ship mock-first and mark live mode unverified.
2. **Database** — use local Postgres in Docker and keep Supabase as a connection-string swap, or use a hosted Supabase project during development.
3. **Local Docker** — Docker is not installed on the current machine. Install it for end-to-end verification, or rely on local SQLite tests plus CI compose validation.
4. **Live link** — optional submission bonus; decide after the core demo is stable.
