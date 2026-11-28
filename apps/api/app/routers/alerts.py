from __future__ import annotations

from fastapi import APIRouter

from ..domain.ops_schemas import OpsAlertAction, OpsAlertOut
from ..services import ops as ops_service
from .deps import DbSession

router = APIRouter(tags=["alerts"])


@router.post("/alerts/{alert_id}/acknowledge", response_model=OpsAlertOut)
def acknowledge_alert(
    alert_id: str,
    db: DbSession,
    payload: OpsAlertAction | None = None,
) -> OpsAlertOut:
    actor = payload.actor if payload else ops_service.OPS_ACTOR
    return ops_service.acknowledge_alert(db, alert_id, actor)


@router.post("/alerts/{alert_id}/resolve", response_model=OpsAlertOut)
def resolve_alert(
    alert_id: str,
    db: DbSession,
    payload: OpsAlertAction | None = None,
) -> OpsAlertOut:
    actor = payload.actor if payload else ops_service.OPS_ACTOR
    return ops_service.resolve_alert(db, alert_id, actor)
