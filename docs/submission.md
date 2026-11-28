# BusFeed — submission checklist

## 1. Code

- **Workspace:** local `D:\BusFeed` build. The GitHub repository was deleted at the user's request, so there is no public repo link.
- **One-command start:**
  ```bash
  docker compose up --build
  ```
- **App:** http://localhost:3000
- **API proxy:** http://localhost:3000/backend/health

No `.env` file and no API keys are required. Docker Desktop with WSL2 is required on Windows.

Verified locally and in GitHub Actions:

- API tests: pass.
- Next.js production build: pass.
- Docker Compose build + startup + **/backend/health**: pass.

## 2. Demo video

- **File:** `docs/demo/BusFeed_Demo.mp4` (2:35)
- **Captions:** `docs/demo/BusFeed_Demo.srt`
- **Format:** 1440×900, H.264/AAC, synthetic narration.
- **Content:** dashboard, journey selection, natural Hinglish simulator, complaint/FAQ flow, call record, dashboard update and integrations.

Suggested YouTube title:

> BusFeed — voice-first passenger feedback for bus operators | prototype demo

Suggested description:

> BusFeed turns every completed bus journey into a two-minute AI phone conversation. The prototype captures multilingual feedback, follows up on complaints, answers company FAQs and puts structured ratings into an operator dashboard.
>
> This demo uses the labelled mock simulator and does not dial a real number. The live Bolna path has separately been verified with a test call, using the same API, agent tools and database.
>
> Built for the Wispr × Scaler hackathon.

The video is intentionally recorded in mock mode. Do not describe it as a live Bolna call. It demonstrates the natural Hinglish conversation style and the same structured feedback path used by live calls.

## 3. Pitch deck

- **PDF:** `docs/BusFeed_Pitch_Deck.pdf`
- **Source/outline:** `docs/pitch-deck.md`
- **Generator:** `docs/generate_deck.py`

The deck covers the problem, solution, target users, illustrative reach, business model, dependencies/risks, launch plan and prototype proof.

## 4. Live link (optional)

**Temporary tunnel:** https://albany-roulette-richardson-strain.trycloudflare.com

This is a Cloudflare quick tunnel to the local Docker app. It is useful for an immediate test, but it is **not a permanent host**: it stops working if the machine, Docker, or the `cloudflared` process stops. Live calling remains locked to `TEST_PHONE_NUMBER`; the mock simulator works for every visitor.

For a permanent deploy:

- Use a host that can run the Dockerfile/web app and persistent storage for the SQLite volume, or point `DATABASE_URL` at Supabase Postgres or `TURSO_DATABASE_URL` at Turso.
- Set `API_PUBLIC_URL` to the public web origin for Bolna tool/webhook URLs.
- Keep the demo in mock mode unless Bolna credentials and a real test number are configured.

## 5. Live Bolna status

**Agent created and verified through the Bolna MCP.** The agent is `BusFeed — Sahyadri Roadways (Hindi)`, status `processed`.

Verified:

- Agent prompt, welcome message and language settings read back from Bolna.
- Prompt explicitly steers the voice away from Sanskritised Hindi and literary Marathi, with everyday Hinglish and code-switched Marathi examples.
- Four agent tools attached: journey context, FAQ, feedback capture and complaint escalation.
- Public agent-tool and webhook URLs reachable through the tunnel.
- Live-call API is configured.
- Seeded passenger numbers are rejected.
- Live calls are locked to `TEST_PHONE_NUMBER` in demo mode, so a public dashboard cannot dial arbitrary numbers.
- **One real test call connected** to the configured test number (`•••• 0340`).
- The agent switched between Hindi, English and Marathi during the call.
- `get_journey_context` and `lookup_faq` were called successfully through the public tool routes.
- The completed webhook delivered the transcript and final call status.
- The call cost about ₹18 and lasted 2:39.

Issue found and fixed:

- The first live call ended before the agent called `record_feedback`/`flag_complaint`, so the dashboard initially had no structured feedback.
- A post-call fallback now derives feedback and complaints from Bolna's summary/transcript.
- The existing call record was backfilled with overall 3/5, a punctuality complaint, bus condition 4/5, staff 4/5 and a callback request.
- The agent prompt now asks it to save feedback as soon as it has the overall rating plus two category answers, and to flag complaints immediately.

The recording is intentionally not exposed in the public dashboard.

Required `.env` for the test:

```env
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...
AGENT_TOOL_TOKEN=...
BOLNA_WEBHOOK_TOKEN=...
API_PUBLIC_URL=https://<public-web-origin>
TEST_PHONE_NUMBER=+91...
```

The demo video is intentionally mock mode and does not claim a live call. The live agent exists separately; its real test call is documented above.

## 6. Known gaps

- The live agent's rewritten natural-language prompt has not yet had a second outbound test call.
- The GitHub repository was deleted at the user's request; the code lives in the local workspace.
- Turso requires the optional libSQL build (`INSTALL_TURSO=true`).
- No admin authentication; synthetic demo data only.
- No real booking-system integration.
- No permanent public host.

## 7. Final checks

- [x] Local codebase with one-command Docker start
- [ ] Public GitHub repository (deleted at the user's request; local workspace only)
- [x] `docker-compose.yml` with port 3000
- [x] No secrets committed; `.env.example` present
- [x] App starts with no `.env`
- [x] Main screen is the BusFeed dashboard
- [x] 300+ lines of original code
- [x] API tests and production web build
- [x] Docker Compose smoke test
- [x] PDF pitch deck
- [x] 2:35 demo video rendered
- [x] Bolna agent created and verified through MCP
- [x] One live Bolna test call connected and webhook finalised
- [x] Live feedback fallback and prompt hardening
- [x] Natural Hinglish and code-switched Marathi copy in simulator, seed and agent prompt
- [x] Temporary live tunnel
- [ ] Upload the demo video to YouTube
- [ ] Optional permanent live link
