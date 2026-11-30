# Submission checklist

Use this in order. Each box is a thing the form or a judge can check.

## 1 · Public repo

- [ ] Repo is **public** (open the URL in a private window while logged out).
- [ ] `LICENSE` present, or the repo is clearly marked as a prototype.
- [ ] No `.env`, no real keys, no tokens in history:
  ```bash
  git grep -nE "(sk-|API_KEY=[^ ]+|TOKEN=[^ ]+)" -- . ':!*.example' ':!docs/**'
  git log -p --all -S "BOLNA_API_KEY=" --oneline | head
  ```
- [ ] No passenger data, no `backups/`, no `*.db`, no `node_modules`, no `.venv`.
- [ ] Screenshots either removed or moved under `docs/screenshots/`.
- [ ] `README.md` describes **this** product: routes → buses → riders, conductor
  voice, ops loop. Remove the old "feedback platform" and hackathon wording.
- [ ] `README.md` says how to start and what needs a key.
- [ ] `.env.example` lists every variable with an empty or placeholder value.

## 2 · Starts without secrets

Run this from a fresh clone, not your working tree:

```bash
git clone <repo-url> /tmp/busfeed-check
cd /tmp/busfeed-check
test ! -f .env && echo "no .env: ok"
docker compose up --build
```

Verified on 30 Nov from a clean `git archive` of `HEAD` with no `.env`:
`/api/health` returned `status=ok`, `database=sqlite`,
`schema_revision=0008_nullable_consent`; `/`, `/conductor`,
`/trips/trp_demo_001`, `/trips/trp_demo_001/log` and `/settings` all returned
200, and the worker heartbeat was fresh.

- [ ] `http://localhost:3000` shows the ops home with seeded data.
- [ ] `http://localhost:3000/conductor` shows the Pune → Mumbai trip.
- [ ] `http://localhost:3000/backend/health` returns `status: ok`.
- [ ] Worker heartbeat is fresh on the home strip.
- [ ] No key is required to reach any of the above.
- [ ] With voice keys absent, the recorder shows "key not set" or falls back to
  the Type tab. It must not crash the page.
- [ ] `docker compose down -v`, then `up` again — the seed still works.

## 3 · YouTube video

- [ ] Length **≤ 3:00** (check the YouTube player, not the file).
- [ ] Visibility **Public** or **Unlisted** (never Private).
- [ ] Plays in a private window with no account.
- [ ] Shows a real voice interaction, with the transcript visible.
- [ ] Says "mock provider" on screen if the outbound call is simulated.
- [ ] Captions uploaded (`.srt`); Hindi auto-captions will be poor.
- [ ] Title and description match `DEMO_SCRIPT.md`.

## 4 · Pitch deck

- [ ] PDF, **≤ 30 pages**, **≤ 10 MB**:
  ```bash
  python docs/build-for-bharat/generate_deck.py
  ```
- [ ] Covers: problem, users, solution, market, third-party dependencies with
  cost and availability risk, go-to-market, launch plan.
- [ ] Every number is either measured or labelled as an assumption.
- [ ] No slide depends on an image to make sense.
- [ ] Opens on a phone.

## 5 · Live link (optional)

- [ ] Public URL, no login, same build as the repo.
- [ ] Named tunnel, not a `trycloudflare.com` quick tunnel.
- [ ] Reachable for the whole evaluation window, or omit it.

## 6 · Submit

- [ ] Fill every field; the draft is editable until you press Submit.
- [ ] Press **Submit by 21:00 IST**, not at 23:59.
- [ ] Confirm the confirmation screen.
- [ ] If verification bounces it back to draft, fix and resubmit immediately.
- [ ] Keep the repo public until Round 2 results are announced (and through
  Round 3 if shortlisted).
