from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import SimulatorStartRequest, SimulatorTurnRequest
from ..services.simulator import SimulatorError, end_session, reply, start_session

router = APIRouter(tags=["simulator"])


def _sim_error(exc: SimulatorError) -> HTTPException:
    message = str(exc)
    status = 404 if "not found" in message.lower() else 400
    return HTTPException(status_code=status, detail=message)


@router.post("/simulator/sessions")
def start_simulator_session(body: SimulatorStartRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return start_session(db, body.journey_id, body.language)
    except SimulatorError as exc:
        raise _sim_error(exc) from exc


@router.post("/simulator/sessions/{call_id}/turns")
def simulator_turn(call_id: str, body: SimulatorTurnRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return reply(db, call_id, body.text, body.language)
    except SimulatorError as exc:
        raise _sim_error(exc) from exc


@router.post("/simulator/sessions/{call_id}/end")
def simulator_end(call_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        return end_session(db, call_id)
    except SimulatorError as exc:
        raise _sim_error(exc) from exc
