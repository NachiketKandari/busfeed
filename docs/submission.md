# BusFeed — submission checklist

## 1. Code

- **Public repository:** https://github.com/NachiketKandari/BusFeed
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

- **File:** `docs/demo/BusFeed_Demo.mp4` (2:22)
- **Captions:** `docs/demo/BusFeed_Demo.srt`
- **Format:** 1440×900, H.264/AAC, synthetic narration.
- **Content:** dashboard, journey selection, multilingual simulator, complaint/FAQ flow, call record, dashboard update and integrations.

Suggested YouTube title:

> BusFeed — voice-first passenger feedback for bus operators | prototype demo

Suggested description:

> BusFeed turns every completed bus journey into a two-minute AI phone conversation. The prototype captures multilingual feedback, follows up on complaints, answers company FAQs and puts structured ratings into an operator dashboard.
>
> This demo uses the labelled mock simulator because no live Bolna credentials were available at recording time. The same API, agent tools and database path are used for live calls.
>
> Code: https://github.com/NachiketKandari/BusFeed
>
> Built for the Wispr × Scaler hackathon.

The video is intentionally recorded in mock mode. Do not describe it as a live Bolna call.

## 3. Pitch deck

- **PDF:** `docs/BusFeed_Pitch_Deck.pdf`
- **Source/outline:** `docs/pitch-deck.md`
- **Generator:** `docs/generate_deck.py`

The deck covers the problem, solution, target users, illustrative reach, business model, dependencies/risks, launch plan and prototype proof.

## 4. Live link (optional)

Not deployed. The app is currently running locally through Docker Compose.

If deploying:

- Use a host that can run the Dockerfile/web app and persistent storage for the SQLite volume, or point `DATABASE_URL` at Supabase Postgres or `TURSO_DATABASE_URL` at Turso.
- Set `API_PUBLIC_URL` to the public web origin for Bolna tool/webhook URLs.
- Keep the demo in mock mode unless Bolna credentials and a real test number are configured.

## 5. Live Bolna status

**Not verified.** No Bolna API key or test number is present.

To enable:

```env
CALL_MODE=live
BOLNA_API_KEY=...
BOLNA_AGENT_ID=...
AGENT_TOOL_TOKEN=...
BOLNA_WEBHOOK_TOKEN=...
API_PUBLIC_URL=https://your-web-origin.example
TEST_PHONE_NUMBER=+91...
```

Then:

1. Create/verify the agent with `integrations/bolna/agent_prompt.md` and `integrations/bolna/tools.md`.
2. Set the webhook to `https://<web-origin>/backend/webhooks/bolna`.
3. Place one explicit test call to `TEST_PHONE_NUMBER`.
4. Compare the execution transcript with the dashboard record.

Until that is done, the UI correctly shows **Bolna not configured**.

## 6. Known gaps

- Live Bolna call not verified.
- Turso requires the optional libSQL build (`INSTALL_TURSO=true`).
- No admin authentication; synthetic demo data only.
- No real booking-system integration.
- No public live link.

## 7. Final checks

- [x] Public GitHub repository
- [x] `docker-compose.yml` with port 3000
- [x] No secrets committed; `.env.example` present
- [x] App starts with no `.env`
- [x] Main screen is the BusFeed dashboard
- [x] 300+ lines of original code
- [x] API tests and production web build
- [x] Docker Compose smoke test
- [x] PDF pitch deck
- [x] 2:22 demo video rendered
- [ ] Upload the demo video to YouTube
- [ ] Configure a live Bolna test call
- [ ] Optional live link
