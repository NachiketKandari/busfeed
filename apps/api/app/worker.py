from __future__ import annotations

import argparse
import logging
import signal
import threading
from datetime import datetime

from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal, init_db
from .services.call_jobs import (
    JobOutcome,
    process_due_jobs,
    recover_stale_jobs,
    touch_heartbeat,
    worker_health,
)
from .services.pilot import calls_paused
from .services.providers import CallProvider, build_provider
from .timeutils import utcnow

logger = logging.getLogger("busfeed.worker")


def run_iteration(
    db: Session,
    provider: CallProvider,
    *,
    now: datetime | None = None,
) -> list[JobOutcome]:
    """Run one pause check, poll and heartbeat cycle.

    This is the seam used by both the long-running process and tests.
    """
    iteration_time = now or utcnow()
    if calls_paused(db):
        touch_heartbeat(
            db,
            status="paused",
            now=iteration_time,
            min_interval=settings.worker_heartbeat_seconds,
        )
        return []

    touch_heartbeat(
        db,
        status="running",
        now=iteration_time,
        min_interval=settings.worker_heartbeat_seconds,
    )
    outcomes = process_due_jobs(db, provider, now=now)
    for outcome in outcomes:
        logger.info(
            "job=%s attempt=%s call=%s job_status=%s retry=%s",
            outcome.job_id,
            outcome.attempt_number,
            outcome.call_status.value,
            outcome.job_status.value,
            outcome.retry_scheduled,
        )
    return outcomes


def check_health() -> bool:
    """Docker/ops health probe for the worker heartbeat."""
    try:
        with SessionLocal() as db:
            return worker_health(db).ready
    except Exception:
        logger.debug("worker health check failed", exc_info=True)
        return False


def _install_signal_handlers(stop_event: threading.Event) -> None:
    def _stop(_signum: int, _frame: object) -> None:
        stop_event.set()

    for signal_name in ("SIGINT", "SIGTERM"):
        signal_value = getattr(signal, signal_name, None)
        if signal_value is None:
            continue
        try:
            signal.signal(signal_value, _stop)
        except (OSError, ValueError):
            logger.debug("could not install %s handler", signal_name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="BusFeed call worker (mock or live Bolna provider)."
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one poll cycle and exit. Useful for smoke tests.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    init_db()

    try:
        provider = build_provider(
            settings.worker_provider,
            settings.mock_call_outcome,
        )
    except ValueError as exc:
        logger.error("%s", exc)
        with SessionLocal() as db:
            touch_heartbeat(db, status="error")
        return 2

    with SessionLocal() as db:
        recovered = recover_stale_jobs(db)
        touch_heartbeat(db, status="starting")
    if recovered["requeued"] or recovered["failed"]:
        logger.warning(
            "recovery: requeued=%s failed=%s",
            recovered["requeued"],
            recovered["failed"],
        )

    logger.info(
        "worker started provider=%s database=%s",
        provider.name,
        settings.database_kind,
    )

    if args.once:
        try:
            with SessionLocal() as db:
                run_iteration(db, provider)
        except Exception:
            logger.exception("worker iteration failed")
            with SessionLocal() as db:
                touch_heartbeat(db, status="error")
            return 1
        with SessionLocal() as db:
            touch_heartbeat(db, status="stopped")
        return 0

    stop_event = threading.Event()
    _install_signal_handlers(stop_event)
    poll_seconds = max(0.5, settings.worker_poll_seconds)

    while not stop_event.is_set():
        try:
            with SessionLocal() as db:
                run_iteration(db, provider)
        except Exception:
            logger.exception("worker iteration failed")
            try:
                with SessionLocal() as db:
                    touch_heartbeat(db, status="error")
            except Exception:
                logger.exception("could not record worker error heartbeat")
        stop_event.wait(poll_seconds)

    with SessionLocal() as db:
        touch_heartbeat(db, status="stopped")
    logger.info("worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
