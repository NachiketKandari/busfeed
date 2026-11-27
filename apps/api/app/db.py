from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


def _resolve_url() -> tuple[str, dict]:
    if settings.turso_database_url:
        try:
            import sqlalchemy_libsql  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "TURSO_DATABASE_URL is set but sqlalchemy-libsql is not installed. "
                "Install apps/api/requirements-turso.txt or unset TURSO_DATABASE_URL."
            ) from exc
        raw = settings.turso_database_url
        if raw.startswith("libsql://"):
            raw = raw[len("libsql://") :]
        url = f"sqlite+libsql://{raw}?secure=true"
        return url, {"auth_token": settings.turso_auth_token, "check_same_thread": False}

    url = settings.database_url
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        parsed = make_url(url)
        database = parsed.database
        if database and database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
    return url, connect_args


database_url, connect_args = _resolve_url()
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)

if database_url.startswith("sqlite") and not database_url.startswith("sqlite+libsql"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def init_db() -> None:
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
