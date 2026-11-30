from __future__ import annotations

import sqlite3
from typing import Any

import libsql

# SQLAlchemy's pysqlite dialect expects a sqlite3-like DB-API module.
paramstyle = "qmark"
sqlite_version_info = libsql.sqlite_version_info
Error = sqlite3.Error
DatabaseError = sqlite3.DatabaseError
OperationalError = sqlite3.OperationalError
IntegrityError = sqlite3.IntegrityError
ProgrammingError = sqlite3.ProgrammingError
InterfaceError = sqlite3.InterfaceError
Binary = sqlite3.Binary
PARSE_DECLTYPES = sqlite3.PARSE_DECLTYPES
PARSE_COLNAMES = sqlite3.PARSE_COLNAMES

_LIBSQL_ERRORS = (ValueError, libsql.Error)
_TRANSACTION_KEYWORDS = {"BEGIN", "COMMIT", "END", "ROLLBACK"}
_NO_BEGIN_KEYWORDS = {"PRAGMA", "SAVEPOINT", "RELEASE", "ATTACH", "DETACH"}


def _coerce_parameter(value: Any) -> Any:
    """libSQL rejects memoryview buffers; SQLAlchemy passes BLOBs that way."""
    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytearray):
        return bytes(value)
    return value


def _clean_parameters(parameters: Any) -> Any:
    if isinstance(parameters, (list, tuple)):
        return tuple(_coerce_parameter(value) for value in parameters)
    if isinstance(parameters, dict):
        return {key: _coerce_parameter(value) for key, value in parameters.items()}
    return parameters


def _translate(exc: BaseException) -> sqlite3.Error:
    message = str(exc)
    upper = message.upper()
    if "CONSTRAINT" in upper or "UNIQUE" in upper or "FOREIGN KEY" in upper:
        return sqlite3.IntegrityError(message)
    if (
        "NO SUCH TABLE" in upper
        or "NO SUCH COLUMN" in upper
        or "SYNTAX ERROR" in upper
        or "SQLITE_ERROR" in upper
    ):
        return sqlite3.OperationalError(message)
    return sqlite3.DatabaseError(message)


class Cursor:
    def __init__(self, connection: Connection, inner: Any) -> None:
        self._connection = connection
        self._inner = inner

    def execute(self, sql: str, parameters: Any = None) -> Cursor:
        self._connection._before_statement(sql)
        try:
            if parameters is None:
                self._inner.execute(sql)
            else:
                self._inner.execute(sql, _clean_parameters(parameters))
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        return self

    def executemany(self, sql: str, seq_of_parameters: Any) -> Cursor:
        self._connection._before_statement(sql)
        try:
            self._inner.executemany(
                sql, [_clean_parameters(row) for row in seq_of_parameters]
            )
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        return self

    def executescript(self, sql_script: str) -> Cursor:
        self._connection._in_transaction = False
        try:
            self._inner.executescript(sql_script)
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        return self

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class Connection:
    """libSQL HTTP connection with explicit BEGIN/COMMIT transaction control.

    The remote driver runs in autocommit mode; SQLAlchemy expects commit and
    rollback to be meaningful, so each connection tracks its own transaction.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self._in_transaction = False

    @property
    def in_transaction(self) -> bool:
        return self._in_transaction

    def _before_statement(self, sql: str) -> None:
        stripped = sql.lstrip()
        keyword = stripped.split(None, 1)[0].upper() if stripped else ""
        if keyword in _TRANSACTION_KEYWORDS:
            self._in_transaction = keyword == "BEGIN"
            return
        if keyword in _NO_BEGIN_KEYWORDS:
            return
        if self._in_transaction:
            return
        try:
            self._inner.execute("BEGIN")
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        self._in_transaction = True

    def cursor(self) -> Cursor:
        return Cursor(self, self._inner.cursor())

    def execute(self, sql: str, parameters: Any = None) -> Cursor:
        return self.cursor().execute(sql, parameters)

    def executemany(self, sql: str, seq_of_parameters: Any) -> Cursor:
        return self.cursor().executemany(sql, seq_of_parameters)

    def commit(self) -> None:
        if not self._in_transaction:
            return
        try:
            self._inner.execute("COMMIT")
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        finally:
            self._in_transaction = False

    def rollback(self) -> None:
        if not self._in_transaction:
            return
        try:
            self._inner.execute("ROLLBACK")
        except _LIBSQL_ERRORS as exc:
            raise _translate(exc) from exc
        finally:
            self._in_transaction = False

    def close(self) -> None:
        try:
            if self._in_transaction:
                self._inner.execute("ROLLBACK")
        except _LIBSQL_ERRORS:
            pass
        finally:
            self._in_transaction = False
            self._inner.close()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def connect(
    database: str,
    timeout: float = 15.0,
    auth_token: str = "",
    **_kwargs: Any,
) -> Connection:
    try:
        inner = libsql.connect(database, timeout=timeout, auth_token=auth_token)
    except _LIBSQL_ERRORS as exc:
        raise _translate(exc) from exc
    return Connection(inner)
