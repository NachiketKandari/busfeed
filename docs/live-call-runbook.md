# Live Bolna call runbook

Use this when you need one real call through Bolna. Local development uses the
mock provider; this runbook adds the live path.

## What is missing today

- `API_PUBLIC_URL` still points at an old quick tunnel, not the named host.
- `BOLNA_AGENT_ID` still points at the legacy prototype agent with the old
  `/backend/...` tools.
- The local worker is running with `WORKER_PROVIDER=mock`.
- The named Cloudflare Tunnel has not been created.
- Marathi has not passed a live quality test; use Hindi or English for the live
  demo unless the tester is comfortable being the first Marathi check.

Do not place the live call until these are fixed and one pre-flight call has
succeeded.

## 1. Public tool and webhook URL

### Preferred: named tunnel

Follow `infra/cloudflared/README.md`:

```bash
cloudflared tunnel login
cloudflared tunnel create busfeed-pilot
cloudflared tunnel route dns busfeed-pilot busfeed-pilot.example.com
cp infra/cloudflared/config.example.yml infra/cloudflared/config.yml
# put the tunnel UUID, credentials path and hostname in config.yml
docker compose --profile tunnel up
```

Set:

```text
API_PUBLIC_URL=https://busfeed-pilot.example.com
```

Verify from outside the machine:

```bash
curl -i https://busfeed-pilot.example.com/api/agent/tools/pilot/trip-context
# 401 or 422, never 200 without the agent token

curl -i https://busfeed-pilot.example.com/api/webhooks/bolna
# 405 or 401, never an open handler

curl -i https://busfeed-pilot.example.com/
# 404
```

The named tunnel routes only `/api/agent/tools/pilot/*` and
`/api/webhooks/bolna`; everything else, including the ops and conductor pages,
returns 404.

### One-off alternative: quick tunnel

For a short demo you can use a Cloudflare quick tunnel to the local API:

```bash
cloudflared tunnel --url http://127.0.0.1:8000
```

Set `API_PUBLIC_URL` to the generated `https://*.trycloudflare.com` URL. This
exposes every FastAPI route on that random URL, including pilot controls and
ops data. Use it only for the demo window, close it immediately afterwards, and
prefer the named tunnel for the actual pilot. The URL changes every time, so
recreate the agent whenever it changes.

## 2. Configure the live path

In the private `.env`:

```text
CALL_MODE=live
WORKER_PROVIDER=bolna
API_PUBLIC_URL=https://<public-host>
BOLNA_API_KEY=...
BOLNA_WEBHOOK_TOKEN=...
AGENT_TOOL_TOKEN=...
```

Calls are enabled by default. Pause them from **Call controls** before pointing a
public hostname at the API, then resume only for the call window.

## 3. Add the rider

Open `/trips/<trip-id>`, use **Add a rider** in the passenger manifest: name,
E.164 phone, destination stop and language, then tick the consent box. Press
**Add & call now** to queue the call immediately, or wait for the conductor to
mark their stop.

There is no separate allowlist: the rider's manifest row and recorded consent are
the gate. If the button is disabled, its tooltip names the reason: calls are
paused, the trip is closed, consent is missing or the rider opted out, Bolna is
not configured, or that rider already has a terminal call.

## 4. Create and verify the pilot agent

```bash
python scripts/create_pilot_agent.py
python scripts/sync_bolna_agent.py check
```

`create_pilot_agent.py` reads `integrations/bolna/agent/agent.json` and
`prompt.md`, creates the four-tool agent, writes `BOLNA_AGENT_ID` to `.env` and
verifies the live object against the spec. `check` should say `in sync`.

Then restart the API and worker so they pick up the new `.env`:

```bash
docker compose up -d api worker
```

Local checkout: restart the uvicorn process and the worker process with
`WORKER_PROVIDER=bolna`, `CALL_MODE=live`, and the same `.env`.

Confirm:

```bash
curl -s http://127.0.0.1:8000/api/integrations/status
# live_call_ready: true, worker.ready: true
```

## 5. Pre-flight call (not on stage)

1. Resume calls from the ops home.
2. Open the conductor view for the active trip.
3. Mark **Wakad** arrived.
4. On the trip page, click **Reschedule now**.
5. Answer the phone. Keep the call under 90 seconds.
6. Confirm:
   - the attempt moves to `completed`;
   - a feedback record appears with the rating and note;
   - the transcript and agent tool events are present;
   - the webhook did not duplicate the record.
7. Pause calls, reset the seed again, and leave the demo ready to repeat the
   call live.

If the pre-flight call fails, do not attempt it on stage.

## 6. The live-call demo segment

Insert this in place of the mock call at about 3:15 in `docs/demo-flow.md`.

**Say:**

> We are going to call the rider now. They are on the manifest with consent on
> file, and the agent has the trip, stop and language context. The call is about
> 90 seconds.

**Do:** Resume calls, mark **Reached Wakad**, open **Call coverage**, click
**Call now**. Put the phone on speaker.

**Tester script:**

> “Hello?”
>
> “Haan, main Wakad pe utar gaya.”
>
> “Overall 4 out of 5.”
>
> “Bus 10 minute late thi, baaki journey clean thi.”
>
> “Nahi, callback ki zaroorat nahi.”
>
> “Thanks, bye.”

If it is after 21:00, expect the safety question; the tester should answer
“Haan, safely pahunch gaya.”

**Say while the call runs:**

> Priya is calling `get_trip_context`, then saving the rating and the one
> concrete issue. The call is in the passenger’s language, not a form.

**Do:** After the call, refresh the trip page or open **Feedback**. Show the new
record, transcript and issue. If the agent missed a tool call, the terminal
webhook will still recover a conservative fallback; show the source honestly.

**Say:**

> The call is now a database record: attempt, transcript, feedback, issue and
> any alert. Ops can act on it immediately.

## 7. Fallbacks

| Failure | What to do |
| --- | --- |
| No answer | One retry is scheduled after 10 minutes. Do not wait on stage; switch to the seeded feedback walkthrough. |
| Call drops | `call-disconnected` stays in progress; the final `completed` webhook finalises. Show the attempt state and the stored payload. |
| Tunnel is down | Do not fake a call. Use the mock walkthrough and say the live path is pending. |
| Agent misses a tool | The post-call fallback recovers explicit rating/summary; show `source=fallback`. |
| Marathi quality is poor | Switch to Hindi/English for the live call and mark Marathi as pending. |
| Bolna rejects the call | Check `/api/integrations/status`, the agent ID and the API key before retrying. |

## 8. After the call

- Pause calls.
- Reset the seed if the next run needs the same initial state.
- Close the quick tunnel if you used one.
- Do not leave live dialling on unattended.

## The one-line claim

> “This is one real call through the same agent tools and webhook the product
> uses; the rest of the walkthrough is sample data.”
