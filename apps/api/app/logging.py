"""Central logging and telemetry setup for the BusFeed API and worker.

One module owns handler configuration so the API process, the call worker and
CLI helpers all write the same shape of log line:

* stdout, which Docker captures (``docker compose logs -f api``);
* a size-rotated UTF-8 file under ``LOG_DIR`` (``api.log`` / ``worker.log``);
* an optional JSON-lines format for a future log shipper;
* an optional Sentry hook that stays dormant until ``SENTRY_DSN`` is set.

Privacy: request bodies, query strings, phone numbers and headers are never
logged. The request middleware records only method, path, status, duration and
a request id. Set ``send_default_pii=False`` in Sentry for the same reason.

Usage::

    from .logging import get_logger, setup_logging

    setup_logging("api")
    logger = get_logger("api")
    logger.info("started env=%s", settings.app_env)
"""

from __future__ import annotations

import contextvars
import json
import logging
import logging.handlers
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from .config import settings

LOGGER_NAMESPACE = "busfeed"

# The current HTTP request id (or worker job id) for log correlation. A
# ContextVar keeps concurrent async requests from leaking ids into each other.
REQUEST_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "busfeed_request_id", default=None
)

# Attributes every LogRecord already carries; anything else is a caller-supplied
# ``extra`` field worth putting into a JSON log line.
_RESERVED_RECORD_ATTRS = frozenset(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__
) | {"message", "asctime", "request_id"}

_CONFIGURED_SERVICE: str | None = None
_SENTRY_ACTIVE = False


class RequestIdFilter(logging.Filter):
    """Attach the active request id to every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = REQUEST_ID.get() or "-"
        return True


class UtcTextFormatter(logging.Formatter):
    """Human-readable line with a UTC timestamp."""

    converter = time.gmtime

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s %(levelname)-8s %(name)s [%(request_id)s] %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )


class JsonFormatter(logging.Formatter):
    """One JSON object per line, with caller ``extra`` fields preserved."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = self.formatStack(record.stack_info)

        for key, value in record.__dict__.items():
            if key not in _RESERVED_RECORD_ATTRS and not key.startswith("_"):
                payload[key] = value

        return json.dumps(payload, ensure_ascii=False, default=str)


def _resolve_level(level: str | int | None) -> int:
    if isinstance(level, int):
        return level
    raw = (level or settings.log_level or "INFO").strip().upper()
    resolved = logging.getLevelName(raw)
    if isinstance(resolved, int):
        return resolved
    logging.getLogger(LOGGER_NAMESPACE).warning(
        "unknown LOG_LEVEL=%r; falling back to INFO", raw
    )
    return logging.INFO


def _make_formatter(json_format: bool) -> logging.Formatter:
    return JsonFormatter() if json_format else UtcTextFormatter()


def _remove_our_handlers() -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_busfeed_handler", False):
            root.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                logging.getLogger(__name__).debug(
                    "could not close log handler", exc_info=True
                )


def _add_handler(
    handler: logging.Handler,
    *,
    level: int,
    json_format: bool,
    service: str,
) -> logging.Handler:
    handler.setLevel(level)
    handler.setFormatter(_make_formatter(json_format))
    handler.addFilter(RequestIdFilter())
    handler._busfeed_handler = True  # type: ignore[attr-defined]
    handler._busfeed_service = service  # type: ignore[attr-defined]
    logging.getLogger().addHandler(handler)
    return handler


def setup_logging(
    service: str = "api",
    *,
    force: bool = False,
    level: str | int | None = None,
    log_dir: str | Path | None = None,
    log_file: str | None = None,
    to_file: bool | None = None,
    json_format: bool | None = None,
    max_bytes: int | None = None,
    backup_count: int | None = None,
) -> Path | None:
    """Configure process logging once and return the active file path.

    ``service`` names the log file (``api`` -> ``api.log``). All keyword
    arguments override ``Settings`` so tests and small scripts can use a
    temporary directory without mutating global settings.
    """

    global _CONFIGURED_SERVICE
    if _CONFIGURED_SERVICE is not None and _CONFIGURED_SERVICE == service and not force:
        return _current_log_path()

    resolved_level = _resolve_level(level)
    json_output = settings.log_json if json_format is None else json_format
    write_file = settings.log_to_file if to_file is None else to_file
    rotation_bytes = settings.log_max_bytes if max_bytes is None else max_bytes
    backups = settings.log_backup_count if backup_count is None else backup_count
    directory = Path(log_dir).expanduser() if log_dir else settings.log_dir_path
    file_name = log_file or settings.log_file_name or f"{service}.log"

    _remove_our_handlers()

    root = logging.getLogger()
    root.setLevel(resolved_level)

    console = logging.StreamHandler(sys.stdout if sys.stdout is not None else sys.stderr)
    _add_handler(
        console,
        level=resolved_level,
        json_format=json_output,
        service=service,
    )

    file_path: Path | None = None
    if write_file:
        try:
            directory.mkdir(parents=True, exist_ok=True)
            file_path = directory / file_name
            file_handler = logging.handlers.RotatingFileHandler(
                file_path,
                maxBytes=max(0, rotation_bytes),
                backupCount=max(0, backups),
                encoding="utf-8",
            )
            _add_handler(
                file_handler,
                level=resolved_level,
                json_format=json_output,
                service=service,
            )
        except OSError:
            # A read-only container or a bad mount must not take the service
            # down. stdout is still collected by Docker.
            logging.getLogger(LOGGER_NAMESPACE).warning(
                "could not open log file %s; continuing with stdout only",
                directory / file_name,
                exc_info=True,
            )
            file_path = None

    # Keep third-party noise out of the application log unless debugging.
    if resolved_level > logging.DEBUG:
        for noisy in ("httpx", "httpcore", "urllib3", "sqlalchemy.engine"):
            logging.getLogger(noisy).setLevel(logging.WARNING)

    # Uvicorn configures its own handlers before importing the app. Forward
    # its error output through our formatter and drop its duplicate access log;
    # RequestLoggingMiddleware records requests instead.
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        for handler in list(uvicorn_logger.handlers):
            uvicorn_logger.removeHandler(handler)
        uvicorn_logger.propagate = True
        uvicorn_logger.setLevel(resolved_level)
    access_logger = logging.getLogger("uvicorn.access")
    for handler in list(access_logger.handlers):
        access_logger.removeHandler(handler)
    access_logger.propagate = False
    access_logger.setLevel(logging.WARNING)

    logging.captureWarnings(True)
    _CONFIGURED_SERVICE = service

    get_logger(service).debug(
        "logging configured level=%s file=%s json=%s",
        logging.getLevelName(resolved_level),
        file_path or "-",
        json_output,
    )
    return file_path


def _current_log_path() -> Path | None:
    for handler in logging.getLogger().handlers:
        if isinstance(handler, logging.handlers.RotatingFileHandler) and getattr(
            handler, "_busfeed_handler", False
        ):
            return Path(handler.baseFilename)
    return None


def reset_logging() -> None:
    """Detach and close handlers installed by :func:`setup_logging`.

    Used by tests so a temporary log file is not left open on Windows.
    """
    global _CONFIGURED_SERVICE
    _remove_our_handlers()
    _CONFIGURED_SERVICE = None


def get_logger(name: str) -> logging.Logger:
    """Return a namespaced logger, e.g. ``get_logger("worker")``."""
    if name == LOGGER_NAMESPACE or name.startswith(f"{LOGGER_NAMESPACE}."):
        return logging.getLogger(name)
    return logging.getLogger(f"{LOGGER_NAMESPACE}.{name}")


def init_sentry(service: str) -> bool:
    """Enable Sentry when ``SENTRY_DSN`` is configured.

    The SDK is optional on purpose: a missing package logs one warning instead
    of breaking startup. No DSN means no network calls and no telemetry.
    """

    global _SENTRY_ACTIVE
    if _SENTRY_ACTIVE:
        return True

    dsn = settings.sentry_dsn.strip()
    if not dsn:
        return False

    try:
        import sentry_sdk
    except ImportError:
        get_logger(service).warning(
            "SENTRY_DSN is set but sentry-sdk is not installed; "
            "run `pip install sentry-sdk` to enable error reporting"
        )
        return False

    options: dict[str, Any] = {
        "dsn": dsn,
        "environment": settings.sentry_environment or settings.app_env,
        "release": settings.sentry_release or None,
        "traces_sample_rate": max(0.0, settings.sentry_traces_sample_rate),
        "max_request_body_size": "never",
        "attach_stacktrace": True,
    }
    # Sentry 2.x calls the privacy switch send_default_pii; 3.x replaces it
    # with a structured data_collection policy. Support whichever is installed.
    try:
        from sentry_sdk.consts import DEFAULT_OPTIONS as _SENTRY_OPTIONS

        supports_data_collection = "data_collection" in _SENTRY_OPTIONS
    except Exception:  # noqa: BLE001 - an unknown SDK shape uses the safe path
        supports_data_collection = False

    if supports_data_collection:
        options["data_collection"] = {
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "stack_frame_variables": False,
            "frame_context_lines": 0,
            "gen_ai": {"inputs": False, "outputs": False},
            "graphql": {"document": False, "variables": False},
            "mcp": {"inputs": False, "outputs": False},
            "queues": False,
            "database_query_data": False,
        }
    else:
        options["send_default_pii"] = False

    try:
        sentry_sdk.init(**options)
    except (TypeError, ValueError):
        get_logger(service).warning(
            "Sentry initialization failed; continuing without telemetry",
            exc_info=True,
        )
        return False

    _SENTRY_ACTIVE = True
    get_logger(service).info(
        "sentry enabled environment=%s",
        settings.sentry_environment or settings.app_env,
    )
    return True


def tag_request_id(request_id: str) -> None:
    """Attach the request id to the current Sentry scope when enabled."""
    if not _SENTRY_ACTIVE:
        return
    try:
        import sentry_sdk

        sentry_sdk.set_tag("request_id", request_id)
    except Exception:
        logging.getLogger(__name__).debug("could not tag Sentry request", exc_info=True)


def _safe_request_id(raw: bytes | str | None) -> str:
    if not raw:
        return uuid.uuid4().hex[:16]
    text = raw.decode("latin-1") if isinstance(raw, bytes) else raw
    cleaned = "".join(ch for ch in text if ch.isprintable())[:64].strip()
    return cleaned or uuid.uuid4().hex[:16]


class RequestLoggingMiddleware:
    """Pure-ASGI middleware for request ids, timing and access logs."""

    def __init__(self, app: Any, *, service: str = "api") -> None:
        self.app = app
        self.logger = get_logger(f"{service}.request")

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        incoming = next(
            (
                value
                for key, value in scope.get("headers", [])
                if key.lower() == b"x-request-id"
            ),
            None,
        )
        request_id = _safe_request_id(incoming)
        method = scope.get("method", "?")
        path = scope.get("path", "/")
        status_code = 500
        failed = False

        async def send_with_request_id(message: dict) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = message.setdefault("headers", [])
                if not any(key.lower() == b"x-request-id" for key, _ in headers):
                    headers.append((b"x-request-id", request_id.encode("latin-1")))
            await send(message)

        token = REQUEST_ID.set(request_id)
        tag_request_id(request_id)
        started = time.perf_counter()
        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            failed = True
            raise
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            if path == "/api/health" and not settings.log_http_health:
                log_level = logging.DEBUG
            elif failed or status_code >= 500:
                log_level = logging.ERROR
            elif status_code >= 400:
                log_level = logging.WARNING
            else:
                log_level = logging.INFO

            self.logger.log(
                log_level,
                "request method=%s path=%s status=%s duration_ms=%.1f",
                method,
                path,
                status_code,
                duration_ms,
                exc_info=failed,
            )
            REQUEST_ID.reset(token)


# Timestamps in JSON output are already formatted as UTC by the formatter.
__all__ = [
    "REQUEST_ID",
    "RequestIdFilter",
    "RequestLoggingMiddleware",
    "UtcTextFormatter",
    "get_logger",
    "init_sentry",
    "reset_logging",
    "setup_logging",
    "tag_request_id",
]
