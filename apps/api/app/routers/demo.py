from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from ..db import Base, SessionLocal, engine
from ..models import Call, Company, Journey, Passenger
from ..services.simulator import reset_sessions

router = APIRouter(tags=["demo"])


@router.post("/demo/reset")
def reset_demo() -> dict:
    from ..config import settings
    from ..seed import seed_database

    if not settings.demo_mode:
        raise HTTPException(status_code=403, detail="Demo reset is disabled.")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database()
    reset_sessions()
    with SessionLocal() as db:
        return {
            "ok": True,
            "passengers": db.scalar(select(func.count(Passenger.id))) or 0,
            "journeys": db.scalar(select(func.count(Journey.id))) or 0,
            "calls": db.scalar(select(func.count(Call.id))) or 0,
            "company": db.scalar(select(Company.name)) or None,
        }
