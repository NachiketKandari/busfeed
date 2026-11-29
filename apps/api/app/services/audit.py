"""Durable trip activity log."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from ..domain.models import AuditEvent
from ..timeutils import utcnow

OPS_ACTOR = "Ops Lead"


def record(
    db: Session,
    *,
    trip_id: str,
    action: str,
    summary: str,
    actor: str = "operations",
    details: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> AuditEvent:
    """Stage one audit row. The caller owns the transaction."""
    event = AuditEvent(
        id=f"aud_{uuid4().hex}",
        trip_id=trip_id,
        action=action,
        actor=actor,
        summary=summary,
        details=json.dumps(details, ensure_ascii=False, default=str)
        if details
        else None,
        created_at=now or utcnow(),
    )
    db.add(event)
    return event
