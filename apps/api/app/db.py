from collections.abc import Generator
from pathlib import Path

from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _resolve_url() -> tuple[str, dict]:
    if settings.uses_turso:
        if not settings.turso_database_url.strip():
            raise RuntimeError(
                "DB_BACKEND=turso requires TURSO_DATABASE_URL. "
                "Set DB_BACKEND=sqlite for a local database."
            )
        try:
            from . import db_libsql_dialect  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Turso is selected but the libsql driver is not installed. "
                "Install apps/api/requirements-turso.txt or set DB_BACKEND=sqlite."
            ) from exc
        raw = settings.turso_database_url.strip()
        for prefix in ("libsql://", "https://", "http://"):
            if raw.startswith(prefix):
                raw = raw[len(prefix) :]
                break
        raw = raw.rstrip("/")
        if not raw:
            raise RuntimeError("TURSO_DATABASE_URL is set but has no hostname.")
        return f"sqlite+libsql_http://{raw}", {"auth_token": settings.turso_auth_token}

    url = settings.database_url
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 15
        parsed = make_url(url)
        database = parsed.database
        if database and database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
    return url, connect_args


database_url, connect_args = _resolve_url()
engine = create_engine(
    database_url,
    connect_args=connect_args,
    # The HTTP driver is stateless; pre-ping would only add a round trip.
    pool_pre_ping=not settings.uses_turso,
)
SessionLocal = sessionmaker(
    bind=engine, autoflush=False, expire_on_commit=False, class_=Session
)

if database_url.startswith("sqlite") and not database_url.startswith("sqlite+libsql"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.fetchone()
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


def init_db() -> None:
    """Apply versioned migrations; never create tables ad hoc."""
    from .migrations import run_migrations

    run_migrations()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
