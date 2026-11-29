from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import SessionLocal, init_db
from .domain.errors import DomainError
from .domain.schemas import WorkerHealthOut
from .domain.seed import seed_clean_subset
from .logging import (
    RequestLoggingMiddleware,
    get_logger,
    init_sentry,
    setup_logging,
)
from .migrations import current_revision
from .routers import (
    agent_tools,
    alerts,
    call_controls,
    call_jobs,
    calls,
    campaigns,
    conductor,
    feedback,
    integrations,
    issues,
    journeys,
    ops,
    overview,
    passengers,
    routes,
    simulator,
    trips,
    webhooks,
)
from .schemas import HealthResponse
from .seed import seed_database
from .services.call_jobs import worker_health

# Configure handlers before the app starts serving so imports, startup and
# request logs all use the same format. Safe to call more than once.
setup_logging("api")
init_sentry("api")
logger = get_logger("api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "api starting env=%s database=%s mode=%s",
        settings.app_env,
        settings.database_kind,
        settings.call_mode,
    )
    init_db()
    # Local SQLite seeds sample data; the hosted database is provisioned separately.
    if settings.seed_legacy_data and settings.database_kind == "sqlite":
        seed_database()
    if settings.seed_sample_data and settings.database_kind == "sqlite":
        with SessionLocal() as db:
            try:
                seed_clean_subset(db)
                db.commit()
            except Exception:
                db.rollback()
                logger.exception("sample seed failed")
                raise
    logger.info("api ready")
    try:
        yield
    finally:
        logger.info("api stopped")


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
# Added last so it wraps CORS and times every request, including failures.
app.add_middleware(RequestLoggingMiddleware, service="api")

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
app.include_router(call_controls.router, prefix="/api")
app.include_router(agent_tools.router, prefix="/api")
app.include_router(webhooks.router, prefix="/api")
app.include_router(integrations.router, prefix="/api")
app.include_router(routes.router, prefix="/api")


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

