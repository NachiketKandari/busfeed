# Build for Bharat · Round 2 plan

**Now:** Mon 30 Nov, ~06:40 IST. **Deadline:** 23:59 IST tonight. **Submit by 21:00.**

You are solo. Four deliverables, one of which is optional. Protect the critical
path: a repo that starts clean, a video under three minutes, a deck that answers
the five questions. Everything else is polish.

- Theme: **Public infrastructure and civic services**
- One-line pitch: *BusFeed is the voice layer for Indian bus operations — the
  conductor speaks, and every rider gets a call in their own language.*
- Core flow for the demo: **conductor speaks → stop is marked → riders are
  called → issue lands in ops.**

---

## The one thing that decides the score

The brief says: *"The main task in your product is done by speaking."*

Today the arrival is a tap. The voice work is the alert, the exception note and
the passenger call. That is real, but a judge watching three minutes may see a
tap-first product.

**Recommendation (P0): add voice arrival to the conductor view.** The conductor
is already looking at exactly one stop — the next one — so the machine does not
have to understand a stop name. It only has to recognise "reached".

- One mic button in the Next stop card.
- Record up to 10 seconds, send to the existing `/api/conductor/transcribe`.
- Match the transcript against a small arrival lexicon (`reached`, `arrived`,
  `pahunch`, `aa gaya`, `पहुंच`, `आ गए`, `पोहोच`), not a stop name.
- On a match, call the existing arrival path for `nextStop.id`.
- On no match, show the transcript and fall back to the tap button.

That is roughly two hours including tests and is the difference between
"voice-first" and "voice-assisted". Estimate: 2h. Risk: low, because it reuses
the transcription endpoint and the existing arrival endpoint.

If it is 13:00 and this is not done, **stop** and ship the tap version. Do not
let it eat the video and deck.

---

## Timeline (IST)

| Time | Task | Output |
| --- | --- | --- |
| 06:45–07:30 | **Clean-clone Compose test** (P0) | `docker compose up` works with no `.env` |
| 07:30–08:15 | Repo hygiene: README, `.env.example`, remove scratch files | Public-ready tree |
| 08:15–10:15 | Voice arrival (only if the 07:30 gate passed) | Demo hero moment |
| 10:15–12:15 | Deck copy + PDF | `BusFeed_BuildForBharat_Deck.pdf` |
| 12:15–12:45 | Create public repo, push, secret scan | GitHub URL |
| 12:45–13:00 | Lunch / reset seed data | Fresh demo state |
| 13:00–16:00 | Record and edit video (aim 2:40) | MP4 under 180s |
| 16:00–16:45 | Upload unlisted to YouTube, check playback | YouTube URL |
| 16:45–18:00 | Optional live link (only if everything else is done) | Bonus |
| 18:00–19:00 | Watch the video cold, fix captions/claims | Final cut |
| 19:00–20:00 | Fill the submission form, verify links | Draft complete |
| 20:00–20:30 | Second pair of eyes or self-review against the brief | Go/no-go |
| **21:00** | **Submit.** Do not wait for 23:59 | Verified submission |

Buffer after 21:00 is for the case where verification bounces the submission
back to draft (private video, repo not public, deck too large).

---

## Workstream 1 — Code on GitHub (P0)

The submission says a feature that needs a key may show "key not set", and the
app must start with `docker compose up` **without** a `.env`.

Already true by design: Compose defaults to `DB_BACKEND=sqlite`,
`WORKER_PROVIDER=mock`, seeds the sample route, and the web app proxies to the
API. But it has not been rebuilt since routes, consent removal and voice landed.

Checklist:

1. Export a clean copy (`git archive`) into a temp directory, so no `.env`,
   `node_modules`, `.venv`, `backups/` or screenshots leak in.
2. Run `docker compose up --build` there with no `.env`.
3. Confirm:
   - `/` renders the ops home with seeded data;
   - `/conductor` renders the trip and the Next stop card;
   - `/api/health` reports `status=ok` and the current schema revision;
   - the worker heartbeat is fresh.
4. Fix whatever breaks, commit, repeat from a fresh clone.
5. Confirm the app degrades politely with no Sarvam/Deepgram/Bolna keys:
   voice shows "key not set" or the Type tab, not a crash.

Do not ship real keys. `.env` is ignored; `.env.example` carries placeholders.

## Workstream 2 — Video (P0)

Use `DEMO_SCRIPT.md`. Two rules: under 3:00, and every spoken claim matches what
is on screen. The outbound call is the mock provider unless you deliberately go
live — say so on screen with a small caption. That is honest and the brief
allows a prototype.

## Workstream 3 — Deck (P0)

Use `DECK.md`. It answers, in order: problem, users, solution, market,
dependencies and their risks, go-to-market, launch plan, team. Keep it under 30
pages and 10 MB. Text is what gets read.

## Workstream 4 — Live link (optional, 15% bonus at most)

Only after the three required items are uploaded. The cheapest credible option is
the existing VPS with Compose and a Cloudflare Tunnel. A quick tunnel
(`trycloudflare.com`) changes hostname on every restart — use a named tunnel, or
accept that the link may die and treat it as a bonus.

---

## Go/no-go gates

- **07:30** — Compose from a clean copy works. If not, everything else waits.
- **10:15** — Voice arrival works or is abandoned. No third option.
- **12:15** — Deck PDF exists and is readable.
- **16:45** — Video uploaded and playable while logged out.
- **21:00** — Submitted.

## What not to do today

- No new product surfaces, no auth, no billing, no migration.
- No refactors for style.
- No attempt to make the live Bolna path work for the video unless the other
  three deliverables are already uploaded.
- No rewriting git history again.

## Risks and mitigations

| Risk | Likelihood | Mitigation |
| --- | --- | --- |
| Compose fails on a clean clone | Medium | Test at 06:45, not at 20:00; keep the known-good `turso` path out of Compose |
| Hindi STT flakes during recording | Medium | Record voice as a separate take; if it fails, use the Type tab and show the transcript from the earlier take |
| Video over 3:00 | High | Script is 2:40; cut the ops section first, never the voice moment |
| Deck over 30 pages | Low | 14 slides |
| Repo contains a key or passenger data | Low | `git grep` scan before push; delete `backups/` from the public tree |
| Submission bounces at 23:00 | Low | Submit at 21:00 |
