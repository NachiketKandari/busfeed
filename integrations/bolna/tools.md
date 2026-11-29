# Pilot tool contract

The pilot agent calls four HTTP tools on the FastAPI service. Every request
carries:

```text
X-Agent-Token: <AGENT_TOOL_TOKEN>
Content-Type: application/json
```

`AGENT_TOOL_TOKEN` is required. A missing server-side token returns `503`, and a
wrong or missing request header returns `401`. There is no open-token fallback.

All four endpoints accept `call_attempt_id`, the id the worker put in
`user_data` for this attempt. Unknown ids return `404`.

## get_trip_context

`POST /api/agent/tools/pilot/trip-context`

```json
{ "call_attempt_id": "cat_..." }
```

Response:

```json
{
  "call_attempt_id": "cat_...",
  "job_id": "cjb_...",
  "trip_id": "trp_...",
  "route": "Pune → Mumbai",
  "service_name": "Deccan Voyager",
  "bus_number": "MH 12 AB 1234",
  "conductor_name": "Rohit Patil",
  "company_name": "Sahyadri Roadways",
  "stop": { "id": "stp_...", "name": "Shivajinagar", "sequence": 2 },
  "passenger_first_name": "Aarav",
  "seat": "12D",
  "language": "hi",
  "attempt_number": 1,
  "is_test": true,
  "late_night": false,
  "ask_safety": false,
  "calls_paused": false,
  "has_feedback": false,
  "has_issue": false,
  "stops": [
    { "id": "stp_...", "name": "Shivajinagar", "sequence": 2 }
  ]
}
```

`late_night` and `ask_safety` are true between 21:00 and 07:00 IST.
`calls_paused` tells the agent to keep the conversation short and not promise a
follow-up call while the ops workspace has paused dialling.

## record_feedback

`POST /api/agent/tools/pilot/record-feedback`

```json
{
  "call_attempt_id": "cat_...",
  "overall_rating": 4,
  "feedback_note": "Bus was clean, left Pune 25 minutes late.",
  "stop_confirmed": true,
  "reported_stop_name": "Shivajinagar",
  "reached_safely": true,
  "safety_detail": null,
  "callback_requested": false,
  "issue_category": "punctuality",
  "issue_description": "Left Pune 25 minutes late without an update.",
  "issue_severity": "medium"
}
```

Only `call_attempt_id` is required, but at least one signal field must be
present. `issue_category` is one of `safety`, `punctuality`, `cleanliness`,
`staff`, `stop_boarding`, `bus_condition`, `other`. `issue_severity` is `low`,
`medium`, `high` or `critical`.

Response:

```json
{
  "saved": true,
  "call_attempt_id": "cat_...",
  "feedback_id": "fb_...",
  "issue_id": "iss_...",
  "alert_id": null
}
```

Repeated calls update the same feedback and issue; they do not create duplicates.

## flag_stop_mismatch

`POST /api/agent/tools/pilot/flag-stop-mismatch`

```json
{
  "call_attempt_id": "cat_...",
  "reported_stop_name": "Kothrud",
  "still_onboard": true,
  "detail": "Passenger is still on the bus; conductor marked Shivajinagar."
}
```

`reported_stop_name` or `reported_stop_id` is required. A mismatch creates a
conductor and ops flag. `still_onboard: true` raises it to urgent.

## flag_safety

`POST /api/agent/tools/pilot/flag-safety`

```json
{
  "call_attempt_id": "cat_...",
  "detail": "Passenger says the driver was speeding and they felt unsafe.",
  "still_onboard": false
}
```

`detail` is required (minimum 3 characters). This creates an urgent safety alert
with an ops "call passenger" action. There is no automated emergency handling.

## Webhook

Bolna posts call events to:

```text
POST /api/webhooks/bolna
X-Bolna-Webhook-Token: <BOLNA_WEBHOOK_TOKEN>
```

The handler stores terminal payloads gzip-compressed in `stored_webhooks`,
finalises the attempt on `completed`, and processes the transcript and
`extracted_data` into feedback, one issue and any alert. Delivery is idempotent;
a repeated event key is a no-op.
