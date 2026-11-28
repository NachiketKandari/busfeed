"""Inspect the compressed Bolna webhook payloads stored after a call.

Examples:

    python scripts/inspect_webhook.py --attempt att_...
    python scripts/inspect_webhook.py --event-key bolna_attempt:att_...:completed
    python scripts/inspect_webhook.py --list

The payload can contain passenger phone numbers and transcript text. Treat the
output as private pilot data and do not paste it into a public issue.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.db import SessionLocal
from app.domain.models import StoredWebhook
from app.services.webhook_store import decompress_webhook
from sqlalchemy import select


def _metadata(row: StoredWebhook) -> dict:
    return {
        "id": row.id,
        "event_key": row.event_key,
        "call_attempt_id": row.call_attempt_id,
        "status": row.status,
        "payload_bytes": row.payload_bytes,
        "compressed_bytes": row.compressed_bytes,
        "ratio": (
            round(row.compressed_bytes / row.payload_bytes, 3)
            if row.payload_bytes
            else None
        ),
        "payload_sha256": row.payload_sha256,
        "created_at": row.created_at.isoformat(),
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Inspect stored webhook payloads.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--attempt", help="Call attempt id")
    target.add_argument("--event-key", help="Webhook event key")
    target.add_argument("--list", action="store_true", help="List recent payloads")
    parser.add_argument("--out", help="Write the decompressed payload to this file")
    parser.add_argument(
        "--full",
        action="store_true",
        help="Print the whole payload instead of the first 5000 characters",
    )
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.list:
            rows = db.scalars(
                select(StoredWebhook)
                .order_by(StoredWebhook.created_at.desc())
                .limit(20)
            ).all()
            print(json.dumps([_metadata(row) for row in rows], indent=2))
            return 0

        query = select(StoredWebhook)
        if args.attempt:
            query = query.where(StoredWebhook.call_attempt_id == args.attempt)
        else:
            query = query.where(StoredWebhook.event_key == args.event_key)
        row = db.scalar(query.order_by(StoredWebhook.created_at.desc()).limit(1))
        if row is None:
            print("No stored webhook found.", file=sys.stderr)
            return 1

        raw = decompress_webhook(row)
        print(json.dumps(_metadata(row), indent=2))

        if args.out:
            Path(args.out).write_bytes(raw)
            print(f"wrote {len(raw)} bytes to {args.out}")
            return 0

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            text = raw.decode("utf-8", errors="replace")
            print(text if args.full else text[:5000])
            return 0

        rendered = json.dumps(payload, indent=2, ensure_ascii=False)
        print(rendered if args.full else rendered[:5000])
        if not args.full and len(rendered) > 5000:
            print("\n[truncated; use --full or --out for the entire payload]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
