# BusFeed — product roadmap boundaries

## V0 — voice pilot (current)

Conductor marks a stop arrival. BusFeed calls the allowlisted live testers who were
destined for that stop, captures feedback, and turns issues into an ops queue. Bolna
is the only voice provider. The UI is private.

## V1 — WhatsApp Business (not now)

A passenger or operator can message a BusFeed WhatsApp bot to give feedback, raise an
issue, ask a question, or ask for a callback. The bot can also send approved templates
such as a post-trip feedback request or a resolution update.

This needs work that is deliberately out of scope for V0:

- Meta WhatsApp Cloud API or a BSP account, webhook verification and a verified number.
- Template approval, opt-in records, and the 24-hour customer-service window.
- Message session state, media handling and delivery-status callbacks.
- A policy for when a WhatsApp conversation should become a voice call.

## Structural rules to keep V1 cheap

1. **Keep the domain channel-neutral.** Trip, stop, manifest passenger, feedback, issue
   and alert are facts about the service, not about a phone call. Voice-specific models
   stay in the voice adapter until a real second channel forces a `Conversation`
   abstraction.
2. **One writing path.** Voice tools, the webhook and a future WhatsApp webhook must all
   write feedback, issues and alerts through the same domain services. Do not create a
   second feedback writer for WhatsApp.
3. **Adapters at the edge.** `app/services/bolna.py` is the voice adapter. A future
   `app/services/whatsapp.py` and `app/routers/webhooks_whatsapp.py` should be additive,
   not a reshape of the domain.
4. **Shared idempotency.** The existing webhook-event/idempotency concept should be
   reusable for WhatsApp delivery and message IDs.
5. **No empty scaffolding.** Do not add WhatsApp tables, clients or routes before the
   channel is approved. Keep this note as the design constraint.
6. **UI nouns.** Where the product means “conversation”, prefer that word over “call”.
   A WhatsApp thread is not a call, and the ops queue should eventually show both.
7. **Consent is separate from the pilot allowlist.** The private allowlist is a V0 safety
   gate. WhatsApp needs its own opt-in record and template policy.

## Likely V1 migration, decided later

If WhatsApp ships, introduce a `Conversation` parent with `channel` (`voice`, `whatsapp`)
and move turns/feedback under it, or add a channel discriminator to the existing
attempt/feedback tables. Choose that when the second channel is real, not before.
