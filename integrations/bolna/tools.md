# Bolna tool contract

The BusFeed API exposes these tools through HTTP. Configure them in the Bolna agent with the header `X-Agent-Token: <AGENT_TOOL_TOKEN>` when token auth is enabled.

Base URL:

```text
https://<API_PUBLIC_URL>/backend/agent/tools
```

`API_PUBLIC_URL` is the public web origin. The Next.js proxy forwards `/backend/*` to FastAPI.

## journey-context

`POST /journey-context`

Request:

```json
{ "call_id": "call_live_..." }
```

Response:

```json
{
  "call_id": "call_live_...",
  "passenger": {
    "id": "psg_001",
    "name": "Aarav Deshpande",
    "phone_masked": "•••• 0001",
    "preferred_language": "hi",
    "consent_status": "granted"
  },
  "journey": {
    "id": "jny_2060",
    "route": "Pune → Mumbai",
    "service_name": "Deccan Voyager",
    "seat": "12D",
    "delay_minutes": 25
  },
  "company": {
    "name": "Sahyadri Roadways",
    "support_phone": "+91 22 0000 0000"
  },
  "consent": { "status": "granted", "can_call": true }
}
```

## faq

`POST /faq`

Request:

```json
{ "query": "Will I get a refund?", "language": "en" }
```

Response:

```json
{
  "found": true,
  "id": "faq_refund",
  "question": "Will I get a refund?",
  "answer": "Refunds ...",
  "score": 3.0
}
```

If no match is found, return the fallback in the agent prompt instead of inventing an answer.

## record-feedback

`POST /record-feedback`

Request:

```json
{
  "call_id": "call_live_...",
  "overall_rating": 4,
  "cleanliness_rating": 5,
  "safety_rating": 5,
  "punctuality_rating": 2,
  "bus_condition_rating": 4,
  "stops_rating": 4,
  "staff_rating": 5,
  "would_recommend": true,
  "suggestion": "The bus left 25 minutes late without a message."
}
```

Response:

```json
{ "saved": true, "call_id": "call_live_...", "overall_rating": 4 }
```

## flag-complaint

`POST /flag-complaint`

Request:

```json
{
  "call_id": "call_live_...",
  "category": "punctuality",
  "description": "Bus left 25 minutes late and no update was sent.",
  "severity": "medium",
  "follow_up_requested": true
}
```

Response:

```json
{ "saved": true, "complaint_id": "compl_...", "call_id": "call_live_..." }
```

## Webhook

Configure the Bolna agent webhook URL:

```text
https://<API_PUBLIC_URL>/backend/webhooks/bolna
```

Set `BOLNA_WEBHOOK_TOKEN` in the API environment. Add the same value as a custom request header from the Bolna webhook configuration:

```text
X-BusFeed-Token: <BOLNA_WEBHOOK_TOKEN>
```

The endpoint is idempotent by execution ID and status. It finalises on `completed`.
