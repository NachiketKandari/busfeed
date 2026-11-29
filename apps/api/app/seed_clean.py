from __future__ import annotations

import argparse
import sys

from .db import SessionLocal, init_db
from .domain.seed import seed_clean_subset
from .logging import setup_logging


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    setup_logging("seed")

    parser = argparse.ArgumentParser(
        description="Seed the sample BusFeed route and trip (idempotent)."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete the sample rows and recreate the route and trip.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Required with --reset; confirms the destructive reset.",
    )
    args = parser.parse_args()
    if args.reset and not args.yes:
        parser.error("--reset requires --yes")

    init_db()
    with SessionLocal() as db:
        try:
            report = seed_clean_subset(db, reset=args.reset)
            db.commit()
        except Exception:
            db.rollback()
            raise

    print(report.model_dump_json(indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
