# BusFeed

**Every journey ends with a conversation.**

BusFeed is a voice-first passenger feedback platform for bus operators. When a journey is marked complete, BusFeed calls the passenger, has a short conversation in English, Hindi or Marathi, and turns the call into structured ratings, complaints and actions in an operations dashboard.

Built for the Wispr × Scaler hackathon, starting with intercity bus travel.

> **Status:** working prototype. The dashboard, seeded data, FastAPI agent tools, mock voice simulator, call records, complaints and campaign settings are implemented. Docker Compose is verified locally and in GitHub Actions. A 2:22 product demo and a PDF pitch deck are included. The live Bolna agent is created and verified through the remote MCP, and a real test call connected successfully. The first live call missed the final feedback-save tool, so a post-call fallback and a hardened prompt were added.

## The loop

1. A journey is marked completed.
2. BusFeed checks consent, calling hours and retry limits.
3. Priya, the AI assistant, calls the passenger.
4. The conversation captures an overall rating, six service ratings and optional complaints.
5. The agent looks up company FAQs and flags urgent issues.
6. The call is finalised and the dashboard updates instantly.

## What works now

- **Overview** — calls, answer rate, completion rate, average rating, complaints and language mix.
- **Journeys** — completed trips, consent state and a one-click simulated call.
- **Voice simulator** — an interactive conversation in English, Hindi and Marathi, with browser voice, quick replies, typing and optional speech recognition.
- **Call detail** — transcript, structured ratings, summary, complaint, agent tool trace and recording metadata.
- **Passengers** — consent, language preference, journey count, calls and average rating.
- **Campaign settings** — calling window, retries, daily cap, languages and question set.
- **Integrations** — explicit Bolna/database/webhook status. A missing key shows a clear setup state; it does not fake a live call.
- **Agent tools** — journey context, FAQ retrieval, feedback capture and complaint escalation.
- **Webhook** — schema validation, optional shared-secret authentication, idempotency and final-status processing.

The public demo uses synthetic passengers, journeys and feedback. No seeded phone number is ever dialled.

## Stack

- **Next.js 16** admin dashboard
- **FastAPI** agent tools, simulator, webhook and business logic
- **SQLAlchemy** data layer
- **SQLite** for the zero-key local and Docker demo
- **Turso / libSQL** optional hosted SQLite
- **Supabase / PostgreSQL** optional hosted Postgres via `DATABASE_URL`
- **Bolna** live outbound calling and multilingual voice orchestration
- **Docker Compose** one-command startup

The data layer defaults to SQLite so judges can start the app with no secrets. Supabase is a Postgres connection-string change; Turso is an optional libSQL build. See [docs/architecture.md](docs/architecture.md).

## Quickstart

```bash
git clone https://github.com/NachiketKandari/BusFeed.git
cd BusFeed
docker compose up --build
```

Open **http://localhost:3000**.

The demo starts with seeded data and mock calling. No `.env` file and no API keys are needed. Docker Desktop with WSL2 is required on Windows.

### Local development

API:

```bash
cd apps/api
python -m venv .venv
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Web:

```bash
cd apps/web
npm ci
npm run dev
```

The web app proxies `/backend/*` to FastAPI using `API_INTERNAL_URL` (default `http://localhost:8000`).

### Tests

```bash
cd apps/api
python -m pytest
```

The test suite covers the API, the full simulator conversation, opt-out handling and webhook idempotency.

## Environment

Copy `.env.example` to `.env` only when you need to override the demo. Do not commit `.env`.

| Variable | Purpose |
| --- | --- |
| `CALL_MODE` | `mock` (default) or `live` |
| `DATABASE_URL` | SQLite by default; set a Supabase/Postgres URL for hosted Postgres |
| `TURSO_DATABASE_URL` / `TURSO_AUTH_TOKEN` | Optional Turso hosted SQLite |
| `BOLNA_API_KEY` | Bolna live calling |
| `BOLNA_AGENT_ID` | Bolna agent created/verified with the MCP or API |
| `BOLNA_WEBHOOK_TOKEN` | Shared secret for inbound webhooks |
| `AGENT_TOOL_TOKEN` | Shared secret for Bolna agent tool calls |
| `API_PUBLIC_URL` | Public web origin used in agent tool and webhook URLs |
| `TEST_PHONE_NUMBER` | Real E.164 number for an explicit live test call |

Live calls require an explicit test number. Seeded passenger numbers are blocked by the API.

## Repository layout

```text
busfeed/
├── apps/
│   ├── web/                    # Next.js dashboard
│   └── api/                    # FastAPI service, tests and seed data
├── integrations/bolna/         # agent prompt and tool contract
├── docs/                       # architecture, demo script, pitch notes
├── docker-compose.yml
├── .env.example
└── README.md
```

## Credentials and security

- No API key is required for the demo.
- `.env` is ignored; only `.env.example` is committed.
- Live Bolna calls never use the synthetic seeded numbers.
- Webhooks are validated with Pydantic and can require a shared-secret header.
- Agent tools can require `X-Agent-Token`.
- The prototype has no admin authentication because it only contains mock data. Do not put real passenger data behind it without adding authentication.

## Known gaps

- The live Bolna agent is created and verified. A real test call connected and used journey context and FAQ tools; the agent missed its final feedback-save tool call on that first run.
- A webhook/backfill fallback now derives structured feedback from Bolna's summary and transcript. The agent prompt has been hardened to save feedback earlier.
- Live calls are locked to the configured `TEST_PHONE_NUMBER` in demo mode, so a public dashboard cannot dial arbitrary numbers.
- Turso requires the optional `requirements-turso.txt` build; local SQLite is the tested path.
- Agent summaries are template-based in mock mode; live Bolna summaries come from the provider payload.
- The prototype does not integrate with a real booking system.
- No app-level authentication, billing or multi-tenant onboarding yet.

## Documentation

- [Architecture](docs/architecture.md)
- [Submission checklist](docs/submission.md)
- [Demo script](docs/demo-script.md)
- [Demo video](docs/demo/BusFeed_Demo.mp4) — generated screen recording with synthetic narration
- [Pitch deck outline](docs/pitch-deck.md)
- [Pitch deck PDF](docs/BusFeed_Pitch_Deck.pdf)
