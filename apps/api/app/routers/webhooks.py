from __future__ import annotations

import hashlib
import json
import secrets
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..domain.models import CallAttempt
from ..models import Call, WebhookEvent
from ..schemas import BolnaWebhookPayload
from ..services.bolna import apply_webhook
from ..services.live_calls import UnknownWebhookStatus, apply_live_webhook
from .deps import DbSession

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _provided_token(request: Request) -> str | None:
    token = request.headers.get("x-busfeed-token") or request.headers.get(
        "x-bolna-webhook-token"
    )
    if token:
        return token
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def _pilot_webhook(
    request: Request,
    db: Session,
    payload: BolnaWebhookPayload,
    raw: bytes,
) -> dict:
    """Clean-schema webhook. A missing token is a configuration error."""
    if not settings.bolna_webhook_token:
        raise HTTPException(
            status_code=503,
            detail="BOLNA_WEBHOOK_TOKEN must be configured for pilot webhooks.",
        )
    provided = _provided_token(request)
    if not provided or not secrets.compare_digest(
        provided, settings.bolna_webhook_token
    ):
        raise HTTPException(status_code=401, detail="Invalid webhook token.")

    if (
        settings.bolna_agent_id
        and payload.agent_id
        and not secrets.compare_digest(payload.agent_id, settings.bolna_agent_id)
    ):
        raise HTTPException(
            status_code=403,
            detail="Webhook agent does not match the pilot agent.",
        )

    try:
        result = apply_live_webhook(db, payload, raw)
    except UnknownWebhookStatus as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"ok": True, **result}


@router.post("/bolna")
async def bolna_webhook(request: Request, db: DbSession) -> dict:
    raw = await request.body()
    try:
        payload_data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400, detail="Webhook body must be JSON."
        ) from exc
    try:
        payload = BolnaWebhookPayload.model_validate(payload_data)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    user_data = payload.user_data or {}
    execution_id = payload.execution_id or payload.id

    # Bolna does not echo user_data on every event, so a clean-schema attempt is
    # identified by its execution id or by the configured agent. Without this,
    # end-of-call webhooks fall through to the legacy handler and the clean
    # attempt never completes.
    clean_attempt_id = None
    if execution_id:
        clean_attempt_id = db.scalar(
            select(CallAttempt.id).where(
                CallAttempt.provider_call_id == execution_id
            )
        )
    agent_matches = bool(
        settings.bolna_agent_id
        and payload.agent_id
        and payload.agent_id == settings.bolna_agent_id
    )
    if (
        user_data.get("call_attempt_id")
        or user_data.get("attempt_id")
        or clean_attempt_id
        or agent_matches
    ):
        return _pilot_webhook(request, db, payload, raw)

    if settings.bolna_webhook_token:
        provided = _provided_token(request)
        if not provided or not secrets.compare_digest(
            provided, settings.bolna_webhook_token
        ):
            raise HTTPException(status_code=401, detail="Invalid webhook token.")
    elif settings.call_mode == "live":
        raise HTTPException(
            status_code=503,
            detail="BOLNA_WEBHOOK_TOKEN must be configured for live webhooks.",
        )

    if not execution_id:
        execution_id = (payload.user_data or {}).get("execution_id") or (
            payload.user_data or {}
        ).get("call_id")
    if not execution_id:
        raise HTTPException(
            status_code=422, detail="Webhook is missing an execution ID."
        )

    event_key = f"{execution_id}:{payload.status.lower()}"
    if db.scalar(select(WebhookEvent).where(WebhookEvent.event_key == event_key)):
        return {"ok": True, "duplicate": True, "event_key": event_key}

    call = db.scalar(select(Call).where(Call.provider_call_id == execution_id))
    if not call:
        user_call_id = (payload.user_data or {}).get("call_id")
        if user_call_id:
            call = db.get(Call, user_call_id)
            if call and not call.provider_call_id:
                call.provider_call_id = execution_id

    if not call:
        db.add(
            WebhookEvent(
                id=f"wh_{uuid.uuid4().hex}",
                event_key=event_key,
                status=payload.status,
                payload_hash=hashlib.sha256(raw).hexdigest(),
            )
        )
        db.commit()
        return {"ok": True, "matched": False, "event_key": event_key}

    result = apply_webhook(db, call, payload)
    db.add(
        WebhookEvent(
            id=f"wh_{uuid.uuid4().hex}",
            event_key=event_key,
            status=payload.status,
            payload_hash=hashlib.sha256(raw).hexdigest(),
        )
    )
    db.commit()
    return {"ok": True, "matched": True, "event_key": event_key, **result}
