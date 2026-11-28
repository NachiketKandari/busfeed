from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import SessionLocal, init_db
from .domain.errors import DomainError
from .domain.ops_demo import seed_ops_demo
from .domain.schemas import WorkerHealthOut
from .domain.seed import seed_clean_subset
from .migrations import current_revision
from .routers import (
    agent_tools,
    alerts,
    call_jobs,
    calls,
    campaigns,
    conductor,
    demo,
    feedback,
    integrations,
    issues,
    journeys,
    ops,
    overview,
    passengers,
    pilot,
    simulator,
    trips,
    webhooks,
)
from .schemas import HealthResponse
from .seed import seed_database
from .services.call_jobs import worker_health


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Local SQLite is the zero-key demo, never the hosted pilot.
    if settings.seed_demo_data and settings.database_kind == "sqlite":
        seed_database()
    if settings.seed_pilot_data and settings.database_kind == "sqlite":
        with SessionLocal() as db:
            try:
                seed_clean_subset(db)
                if settings.seed_ops_demo:
                    seed_ops_demo(db)
                db.commit()
            except Exception:
                db.rollback()
                raise
    yield


app = FastAPI(
    title="BusFeed API",
    version="0.1.0",
    description="Voice-first passenger feedback for bus operators.",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(overview.router, prefix="/api")
app.include_router(calls.router, prefix="/api")
app.include_router(journeys.router, prefix="/api")
app.include_router(passengers.router, prefix="/api")
app.include_router(campaigns.router, prefix="/api")
app.include_router(simulator.router, prefix="/api")
app.include_router(conductor.router, prefix="/api")
app.include_router(call_jobs.router, prefix="/api")
app.include_router(ops.router, prefix="/api")
app.include_router(feedback.router, prefix="/api")
app.include_router(issues.router, prefix="/api")
app.include_router(trips.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(pilot.router, prefix="/api")
app.include_router(agent_tools.router, prefix="/api")
app.include_router(webhooks.router, prefix="/api")
app.include_router(integrations.router, prefix="/api")
app.include_router(demo.router, prefix="/api")


@app.exception_handler(DomainError)
async def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": str(exc)}},
    )


@app.get("/api/health", tags=["health"], response_model=HealthResponse)
def health(response: Response) -> HealthResponse:
    revision = current_revision()
    if revision is None:
        response.status_code = 503

    try:
        with SessionLocal() as db:
            worker = worker_health(db)
    except Exception:  # noqa: BLE001 - health must survive a database outage
        worker = WorkerHealthOut(
            status="unknown",
            ready=False,
            last_seen_at=None,
            age_seconds=None,
            version=None,
        )

    return HealthResponse(
        status="ok",
        service="busfeed-api",
        time=datetime.now(UTC),
        database=settings.database_kind,
        schema_revision=revision,
        db_ok=revision is not None,
        mode=settings.call_mode,
        bolna_configured=settings.bolna_configured,
        worker=worker,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
