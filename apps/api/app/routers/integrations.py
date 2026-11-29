from __future__ import annotations

from fastapi import APIRouter

from ..config import settings
from ..services.call_jobs import worker_health
from ..timeutils import iso_utc, utcnow
from .deps import DbSession

router = APIRouter(tags=["integrations"])


@router.get("/integrations/status")
def integration_status(db: DbSession) -> dict:
    public_url = settings.api_public_url.rstrip("/")
    webhook_url = f"{public_url}/api/webhooks/bolna" if public_url else None
    tools_base = f"{public_url}/api/agent/tools/pilot" if public_url else None
    database_labels = {
        "sqlite": "SQLite (local)",
        "turso": "Turso (cloud SQLite)",
        "postgres": "PostgreSQL / Supabase",
        "unknown": "Unknown database",
    }
    warnings: list[str] = []
    if not settings.bolna_configured:
        warnings.append(
            "Bolna is not configured. Simulated calls and the dashboard are fully available."
        )
    if settings.call_mode == "live" and not settings.bolna_configured:
        warnings.append("Live mode is selected, but Bolna credentials are incomplete.")
    if settings.bolna_configured and not public_url:
        warnings.append(
            "API_PUBLIC_URL is not set, so Bolna cannot reach agent tools or webhooks."
        )
    if settings.bolna_configured and not settings.bolna_webhook_token:
        warnings.append(
            "BOLNA_WEBHOOK_TOKEN is empty. Configure it before accepting live callbacks."
        )
    if not settings.agent_tool_token and settings.bolna_configured:
        warnings.append("AGENT_TOOL_TOKEN is empty. Agent tools are not authenticated.")
    if settings.call_mode == "live" and settings.worker_provider != "bolna":
        warnings.append(
            "CALL_MODE=live but WORKER_PROVIDER is not 'bolna'; the worker will not place live calls."
        )
    worker = worker_health(db)
    if not worker.ready:
        warnings.append(
            "Worker heartbeat is missing or stale. Scheduled call jobs will not be dialled."
        )

    return {
        "timestamp": iso_utc(utcnow()),
        "call_mode": settings.call_mode,
        "live_call_ready": bool(
            settings.bolna_configured
            and public_url
            and settings.bolna_webhook_token
            and settings.agent_tool_token
            and settings.worker_provider == "bolna"
        ),
        "worker_provider": settings.worker_provider,
        "bolna": {
            "configured": settings.bolna_configured,
            "api_key_present": bool(settings.bolna_api_key),
            "agent_id_present": bool(settings.bolna_agent_id),
            "agent_id_tail": settings.bolna_agent_id[-4:]
            if settings.bolna_agent_id
            else None,
            "agent_name": settings.bolna_agent_name or None,
            "from_number_present": bool(settings.bolna_from_number),
            "webhook_token_present": bool(settings.bolna_webhook_token),
            "public_url_configured": bool(public_url),
            "webhook_url": webhook_url,
            "tools_base": tools_base,
            "message": (
                "Bolna is configured. Consent is checked before every call."
                if settings.bolna_configured
                else "Bolna is not configured. Add BOLNA_API_KEY and BOLNA_AGENT_ID to enable live calling."
            ),
        },
        "database": {
            "kind": settings.database_kind,
            "label": database_labels.get(settings.database_kind, "Database"),
            "ready": True,
        },
        "worker": worker.model_dump(mode="json"),
        "simulator": {
            "ready": True,
            "mode": "mock",
            "message": "The local conversation engine is available without any keys.",
        },
        "agent_tools": {
            "token_present": bool(settings.agent_tool_token),
            "base": tools_base,
        },
        "warnings": warnings,
    }
