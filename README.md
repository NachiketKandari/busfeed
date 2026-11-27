# BusFeed

**Every journey ends with a conversation.**

BusFeed is a voice-first passenger feedback platform for bus operators. When a journey is marked complete, BusFeed calls the passenger, has a short conversation in English, Hindi or Marathi, and turns the call into structured ratings, complaints and actions in an operations dashboard.

Built for the Wispr × Scaler hackathon, starting with intercity bus travel.

> **Status:** architecture and repository initialized. The working prototype is in active development. The default demo runs without API keys.

## The loop

1. A journey is marked completed.
2. BusFeed checks consent, calling hours and retry limits.
3. An AI agent calls the passenger and introduces itself as an AI assistant.
4. The conversation captures an overall rating, six service ratings and optional complaints.
5. The agent looks up company FAQs and flags urgent issues.
6. The webhook finalises the call, and the dashboard updates instantly.

## What the prototype will include

- **Overview** — calls, answer rate, completion rate, average rating, complaints and language mix.
- **Journeys** — completed trips, consent state and a one-click test call.
- **Live simulator** — an interactive two-minute voice conversation that persists a real call record in demo mode.
- **Call detail** — transcript, structured ratings, summary, complaint card and agent tool trace.
- **Campaigns** — calling window, retries, language settings and the feedback question set.
- **Integrations** — explicit Bolna and database status, with safe "not configured" states.

## Planned stack

- **Next.js** admin dashboard
- **FastAPI** agent tools, webhook and business logic
- **PostgreSQL / Supabase** persistence
- **Bolna** live outbound calling and multilingual voice orchestration
- **Docker Compose** one-command demo

The default Docker demo will run with a local Postgres database and a deterministic mock voice engine. Live Bolna calling is opt-in through environment variables. Supabase is used through the same Postgres connection string; no Supabase SDK or key is required for the demo.

See [docs/architecture.md](docs/architecture.md) for the proposed architecture and product scope.

## Repository layout

```text
busfeed/
├── apps/
│   ├── web/                 # Next.js admin dashboard
│   └── api/                 # FastAPI service
├── integrations/
│   └── bolna/               # agent config, fixtures and sync notes
├── docs/                    # architecture, demo script, pitch notes
├── docker-compose.yml
├── .env.example
└── README.md
```

## Credentials

No API key is required to start the demo. All credentials are supplied through environment variables.

- Never commit `.env` files or real keys.
- `.env.example` contains placeholders only.
- If a live integration is not configured, the UI shows a clear "not configured" state instead of failing.
- Live Bolna calls are never placed from mock passenger numbers. A real test number must be supplied explicitly.

## Development

Setup instructions will be added with the first runnable build. The goal is:

```bash
docker compose up --build
# open http://localhost:3000
```

No `.env` file and no external credentials should be needed for that command.
