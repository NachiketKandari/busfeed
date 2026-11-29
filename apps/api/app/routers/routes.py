from __future__ import annotations

from fastapi import APIRouter

from ..domain.ops_schemas import RouteCreate, RouteOut
from ..services import routes as routes_service
from .deps import DbSession

router = APIRouter(tags=["routes"])


@router.get("/routes", response_model=list[RouteOut])
def list_routes(db: DbSession) -> list[RouteOut]:
    return routes_service.list_routes(db)


@router.get("/routes/{route_id}", response_model=RouteOut)
def route_detail(route_id: str, db: DbSession) -> RouteOut:
    return routes_service.route_detail(db, route_id)


@router.post("/routes", response_model=RouteOut, status_code=201)
def create_route(payload: RouteCreate, db: DbSession) -> RouteOut:
    return routes_service.create_route(db, payload)
