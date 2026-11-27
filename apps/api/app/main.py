from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .routers import (
    agent_tools,
    calls,
    campaigns,
    demo,
    integrations,
    journeys,
    overview,
    passengers,
    simulator,
    webhooks,
)
from .seed import seed_database
from .timeutils import utcnow


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if settings.seed_demo_data:
        seed_database()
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
app.include_router(agent_tools.router, prefix="/api")
app.include_router(webhooks.router, prefix="/api")
app.include_router(integrations.router, prefix="/api")
app.include_router(demo.router, prefix="/api")


@app.get("/api/health", tags=["health"])
def health() -> dict:
    return {
        "status": "ok",
        "service": "busfeed-api",
        "time": utcnow().isoformat() + "Z",
        "database": settings.database_kind,
        "mode": settings.call_mode,
        "bolna_configured": settings.bolna_configured,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
