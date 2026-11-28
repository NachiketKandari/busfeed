from __future__ import annotations

import logging

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from .config import API_DIR
from .db import engine

logger = logging.getLogger(__name__)

BASELINE_REVISION = "0001_baseline"


def _alembic_config() -> Config:
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "migrations"))
    config.attributes["configure_logger"] = False
    return config


def run_migrations(target_engine: Engine | None = None) -> None:
    """Bring a database to the latest revision.

    Databases created before Alembic was introduced are stamped at the
    baseline revision first, so an existing demo database upgrades in place
    instead of failing on already-present tables.
    """
    active_engine = target_engine or engine
    config = _alembic_config()

    tables = set(inspect(active_engine).get_table_names())
    if "alembic_version" not in tables and "companies" in tables:
        logger.info("pre-Alembic database detected; stamping %s", BASELINE_REVISION)
        with active_engine.connect() as connection:
            config.attributes["connection"] = connection
            command.stamp(config, BASELINE_REVISION)

    with active_engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def current_revision(target_engine: Engine | None = None) -> str | None:
    """Return the applied Alembic revision, or None when the DB is unavailable."""
    try:
        with (target_engine or engine).connect() as connection:
            return connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar()
    except Exception:
        logger.debug("could not read schema revision", exc_info=True)
        return None
