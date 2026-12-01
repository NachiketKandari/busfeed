from __future__ import annotations

import argparse
import signal
import threading
from datetime import datetime

from sqlalchemy.orm import Session

from .config import settings
from .db import SessionLocal, init_db
from .logging import get_logger, init_sentry, setup_logging
from .services.call_controls import calls_paused
from .services.call_jobs import (
    JobOutcome,
    process_due_jobs,
    recover_stale_jobs,
    touch_heartbeat,
    worker_health,
)
from .services.providers import CallProvider, build_provider
from .timeutils import utcnow

logger = get_logger("worker")

# Hosted libSQL (Turso) is single-writer: a heartbeat write can collide with an
# API write and come back as SQLITE_BUSY. Treat that as transient and retry on
# the next poll instead of failing the whole cycle.
_TRANSIENT_LOCK_MARKERS = ("database is locked", "sqlite_busy")


def _is_transient_lock_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return any(marker in message for marker in _TRANSIENT_LOCK_MARKERS)


def _touch_heartbeat_best_effort(
    db: Session,
    *,
    status: str,
    now: datetime | None = None,
    min_interval: float = 0.0,
) -> None:
    """Record liveness without letting a write lock skip job polling.

    The heartbeat is observability, not correctness. If the database is busy we
    roll back and try again on the next poll; a lost heartbeat must never stop
    the worker from processing due jobs.
    """
    try:
        touch_heartbeat(db, status=status, now=now, min_interval=min_interval)
    except Exception as exc:
        if not _is_transient_lock_error(exc):
            raise
        db.rollback()
        logger.warning("heartbeat deferred: database busy; retrying next poll")


def _record_error_heartbeat() -> None:
    try:
        with SessionLocal() as db:
            touch_heartbeat(db, status="error")
    except Exception:
        logger.exception("could not record worker error heartbeat")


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
        _touch_heartbeat_best_effort(
            db,
            status="paused",
            now=iteration_time,
            min_interval=settings.worker_heartbeat_seconds,
        )
        return []

    _touch_heartbeat_best_effort(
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

    setup_logging("worker")
    init_sentry("worker")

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
            _record_error_heartbeat()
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
        except Exception as exc:
            if _is_transient_lock_error(exc):
                # Another writer held the libSQL write lock. The next poll is
                # the retry, so this is expected noise rather than a failure.
                logger.warning("worker iteration deferred: database busy")
            else:
                logger.exception("worker iteration failed")
                _record_error_heartbeat()
        stop_event.wait(poll_seconds)

    with SessionLocal() as db:
        touch_heartbeat(db, status="stopped")
    logger.info("worker stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
