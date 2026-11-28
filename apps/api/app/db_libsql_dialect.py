from __future__ import annotations

from typing import Any

from sqlalchemy import pool
from sqlalchemy.dialects import registry
from sqlalchemy.dialects.sqlite.pysqlite import SQLiteDialect_pysqlite
from sqlalchemy.engine.url import URL

from . import db_libsql


class SQLiteDialect_libsql_http(SQLiteDialect_pysqlite):
    """SQLite dialect for Turso/libSQL over the HTTP client.

    The stock libsql dialect uses WebSockets, which Turso rejected for this
    database. The ``libsql`` package speaks HTTP, is available as a native
    wheel on Windows and Linux, and still exposes a sqlite3-compatible DB-API.
    """

    driver = "libsql_http"
    supports_statement_cache = True
    supports_sane_rowcount = False
    supports_sane_multi_rowcount = False

    @classmethod
    def import_dbapi(cls):
        return db_libsql

    @classmethod
    def get_pool_class(cls, url: URL) -> type[pool.Pool]:
        return pool.QueuePool

    def _get_server_version_info(self, connection: Any):
        return db_libsql.sqlite_version_info

    def set_isolation_level(self, dbapi_connection: Any, level: str) -> None:
        # The remote connection's isolation level is read-only; transactions
        # are managed explicitly by db_libsql.Connection.
        return None

    def on_connect(self):
        def connect(conn: Any) -> None:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return connect

    def create_connect_args(self, url: URL) -> tuple[list[str], dict[str, Any]]:
        host = url.host
        if not host:
            raise ValueError("Turso URL requires a hostname")
        database = f"https://{host}"
        if url.port:
            database = f"{database}:{url.port}"
        return ([database], {"timeout": 15.0})


registry.register(
    "sqlite.libsql_http",
    "app.db_libsql_dialect",
    "SQLiteDialect_libsql_http",
)
