# BusFeed · 3-minute demo script

Target length **2:40**. Hard limit 3:00. One take is better than ten — record
the flow three times and keep the cleanest.

## Before you record

1. Reset to a repeatable state:
   ```bash
   docker compose exec api python -m app.seed_clean --reset --yes
   ```
   If you are on the local dev stack instead, run the same module with
   `DB_BACKEND=sqlite` against a scratch database.
2. Open the app and check `http://localhost:3000/conductor` shows the Pune →
   Mumbai trip with **Talegaon** as the next stop.
3. `Pause calls` is **off**. Worker heartbeat is fresh.
4. Silence Slack, WhatsApp and Windows notifications. Turn on Do Not Disturb.
5. Browser: 1440×900, zoom 100%, bookmarks bar hidden, one window only.
6. Pre-grant microphone permission for `localhost:3000` so no permission dialog
   appears on camera.
7. Record at 1920×1080, 30 fps. OBS with a mic track is the simplest option.
   Record narration live in the same take.
8. Have the deck open in a second window for the closing card.

## Shot list

### 0:00–0:10 · The problem

**On screen:** conductor view, static, cursor resting near the Next stop card.

**Voiceover:**
> "A bus from Pune to Mumbai. Ten riders. Nine stops. Right now the only thing
> telling anyone the bus is here is the conductor shouting."

### 0:10–0:22 · What BusFeed is

**On screen:** slow scroll of the conductor card, then the ops home for two
seconds.

**Voiceover:**
> "BusFeed turns that into a voice loop. The conductor speaks. BusFeed calls
> every rider who needs this stop. Ops sees exactly what happened."

### 0:22–0:55 · Hero: speak the arrival

**On screen:** conductor view. Click the mic in the Next stop card. The UI shows
"Listening…". Speak clearly in Hindi:

> **"तालेगांव पहुंच गए।"**
> *(Talegaon pahunch gaye.)*

Stop the recording. Hold on the transcript, then on the result card:

> **1 call queued** · Talegaon marked as Reached

**Voiceover (under the result):**
> "No menu, no dropdown. He said the bus reached Talegaon, and the one rider
> destined there was queued for a call."

**If voice arrival is not built:** tap **Reached Talegaon** instead and change
the line to *"One tap, because the bus is moving — then the voice work starts."*
Then move the voice moment to the alert at 1:25. Do not fake it.

### 0:55–1:25 · The rider's call

**On screen:** trip detail, Call coverage panel. The new attempt appears, then a
call detail page with the transcript.

**Voiceover:**
> "The rider gets a normal phone call — no app, no form, no smartphone needed.
> The agent confirms the stop, asks for a rating, and listens for a problem, in
> Hindi or Marathi."

**Caption on screen (bottom-left, small, honest):**
> `Outbound call shown with the mock telephony provider.`

Show the transcript lines for 6–8 seconds, enough to read one exchange.

### 1:25–1:55 · Voice alert from the road

**On screen:** conductor view → **Add alert** → **Speak** tab.

Speak:

> **"बस की एसी ठीक से काम नहीं कर रही है, यात्री परेशान हैं।"**
> *(Bus ki AC theek se kaam nahi kar rahi hai, yaatri pareshaan hain.)*

Let the transcript fill the message field. Then click **Raise alert**.

**Voiceover:**
> "Anything the manifest cannot express, he says out loud. It is transcribed,
> tagged to the stop, and it reaches ops in seconds."

### 1:55–2:15 · Ops sees it

**On screen:** ops home urgent strip, then the trip's activity log.

**Voiceover:**
> "Ops gets the alert, the call result and a written trail of who changed what,
> when. No phone tree, no WhatsApp archaeology."

Keep this to one scroll. Do not tour every page.

### 2:15–2:40 · Close

**On screen:** title card or the README top.

**Voiceover:**
> "BusFeed runs with one command, no API keys and a seeded route. The voice
> layer is Sarvam for Indian languages with a Deepgram fallback; calls go through
> Bolna. Built for the operators who move India every day."

End on the repo URL and the live link if you have one.

## Narration notes

- Speak slower than feels natural. Hindi stop names are the only unusual words.
- Never say "AI-powered" without saying what it does in the next sentence.
- Never claim a real call happened if the caption says mock.
- If you mention numbers, use only: ten riders, nine stops, one command, no keys.
- Record the Hindi lines alone first and check the transcript. If the transcript
  is wrong, adjust the phrase, not the microphone.

## Fallback matrix

| Failure | Do this |
| --- | --- |
| Mic permission dialog appears | Re-record; it means the permission was not pre-granted |
| Transcript is empty or wrong | Stop, retake the whole shot; never show a wrong transcript |
| STT provider times out | Switch to the Type tab and type the same sentence; say "voice, or type when the bus is loud" |
| Call attempt does not appear within 10s | Use **Call now** from the manifest, then continue |
| Ops page shows stale data | Hard refresh before recording; the pages are `force-dynamic` |
| Video runs over 3:00 | Cut the ops section to a single 5-second shot |

## Titles and description

**Title:** BusFeed — voice-first bus operations for India

**Description:**
> BusFeed is a voice-first operations layer for Indian bus travel. A conductor
> speaks a stop arrival or a problem; every rider destined for that stop gets a
> phone call in their own language; ops gets the alert, the transcript and an
> audit trail.
>
> This prototype runs with `docker compose up`, no API keys and a seeded Pune →
> Mumbai trip. Outbound calls in this video use the mock telephony provider;
> the same worker path places live Bolna calls when configured.
>
> Speech-to-text: Sarvam (primary, Indian-language auto-detect), Deepgram
> (Hindi fallback). Telephony: Bolna. Built for Build for Bharat, Round 2.

Upload as **Unlisted** at minimum. Verify it plays in a private window before
pasting the link into the form.
