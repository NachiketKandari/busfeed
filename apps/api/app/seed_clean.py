from __future__ import annotations

import argparse
import sys

from .db import SessionLocal, init_db
from .domain.ops_demo import seed_ops_demo
from .domain.seed import seed_clean_subset


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Seed the private BusFeed pilot trip (idempotent)."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete clean-subset rows and recreate the pilot trip.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Required with --reset; confirms the destructive reset.",
    )
    parser.add_argument(
        "--with-ops-demo",
        action="store_true",
        help="Add one completed historical trip with feedback, issues and alerts.",
    )
    args = parser.parse_args()
    if args.reset and not args.yes:
        parser.error("--reset requires --yes")

    init_db()
    demo_report = None
    with SessionLocal() as db:
        try:
            report = seed_clean_subset(db, reset=args.reset)
            if args.with_ops_demo:
                demo_report = seed_ops_demo(db)
            db.commit()
        except Exception:
            db.rollback()
            raise

    print(report.model_dump_json(indent=2))
    if demo_report is not None:
        print("ops_demo=" + str(demo_report.as_dict()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
