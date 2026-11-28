from __future__ import annotations

from fastapi import APIRouter

from ..domain.ops_schemas import OpsHomeOut
from ..services import ops as ops_service
from .deps import DbSession

router = APIRouter(tags=["ops"])


@router.get("/ops/home", response_model=OpsHomeOut)
def home(db: DbSession) -> OpsHomeOut:
    return ops_service.ops_home(db)
