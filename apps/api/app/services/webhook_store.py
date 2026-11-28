from __future__ import annotations

import gzip
import hashlib
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..domain.models import StoredWebhook
from ..timeutils import utcnow


def _should_store(status: str) -> bool:
    if not settings.store_webhook_payloads:
        return False
    allowed = settings.webhook_payload_status_set
    return not allowed or status.lower() in allowed


def store_webhook_payload(
    db: Session,
    *,
    event_key: str,
    call_attempt_id: str | None,
    status: str,
    raw: bytes,
) -> StoredWebhook | None:
    """Store one gzip-compressed raw webhook.

    Terminal events are stored by default. The row is unique per event key, so
    a duplicate delivery or a retry does not grow the table. Oversized payloads
    are skipped rather than blocking the call finalization.
    """
    if not _should_store(status):
        return None
    if (
        settings.webhook_payload_max_bytes > 0
        and len(raw) > settings.webhook_payload_max_bytes
    ):
        return None

    existing = db.scalar(
        select(StoredWebhook).where(StoredWebhook.event_key == event_key)
    )
    if existing is not None:
        return existing

    level = max(1, min(9, settings.webhook_gzip_level))
    compressed = gzip.compress(raw, compresslevel=level, mtime=0)
    record = StoredWebhook(
        id=f"whp_{uuid4().hex}",
        event_key=event_key,
        provider="bolna",
        call_attempt_id=call_attempt_id,
        status=status,
        content_encoding="gzip",
        payload_sha256=hashlib.sha256(raw).hexdigest(),
        payload_bytes=len(raw),
        compressed_bytes=len(compressed),
        payload_blob=compressed,
        created_at=utcnow(),
    )
    db.add(record)
    return record


def decompress_webhook(record: StoredWebhook) -> bytes:
    if record.content_encoding != "gzip":
        raise ValueError(f"Unsupported webhook encoding: {record.content_encoding}")
    return gzip.decompress(record.payload_blob)
