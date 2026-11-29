"""The PostgreSQL engine, its sessions and the shared column types.

One engine serves every project (the database holds them all); which project a session sees is declared in scope.py.
Dates are always stored and read as UTC.
"""
import threading
from datetime import datetime, timezone

from sqlalchemy import DateTime, MetaData, create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from app.infrastructure import config

# Constraint and index names, so every one has a stable name under PostgreSQL's 63-character limit. Check constraints
# keep the full names the models give them (ck_results_fail_has_severity), so "ck" is not here.
NAMING = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}


class Base(DeclarativeBase):
    """The root of every database model."""
    metadata = MetaData(naming_convention=NAMING)


class UtcDateTime(TypeDecorator):
    """A timestamptz column that takes only zone-aware dates and always reads them back in UTC."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Refuse a naive date, and write the date in UTC.

        Raises:
            ValueError: when the date has no time zone.
        """
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("datetime without a time zone: use utcnow()")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        """Return the date read, in UTC."""
        return value.astimezone(timezone.utc) if value is not None else None


def utcnow() -> datetime:
    """Return the current time in UTC, zone-aware."""
    return datetime.now(timezone.utc)


# What every connection of the tool runs with: dates in UTC, and no JIT. The JIT compiled the round's statement for 5
# of its 7 seconds on a large project, where running it took 1.8; a team that runs the
# tool on its own PostgreSQL gets the same, since the setting travels with the connection.
CONNECTION_OPTIONS = "-c timezone=UTC -c jit=off"

# The server's ceilings on one statement and on one wait for a lock. No page takes
# over 1.5s, so 30s is a stuck statement, and a save waits for its project's lock in milliseconds.
# Only the server's connections hold them: the migration and the command line run long statements on purpose.
STATEMENT_TIMEOUT_MS = 30_000
LOCK_TIMEOUT_MS = 10_000
# The server's connections: one for each of AnyIO's 40 worker threads, where every sync route and agent tool
# is called; 20 kept open, 20 more opened under load. A request waits for one at most CONNECTION_WAIT_SECONDS, as long
# as a save waits for its project's lock, then is answered SERVER_BUSY (`sessions.transaction`).
CONNECTIONS_KEPT = 20
CONNECTIONS_MORE = 20
CONNECTION_WAIT_SECONDS = 10
_limited = False


def limit_statements() -> None:
    """Hold every connection opened from now on to the server's ceilings; the app calls it once, as it is built."""
    global _limited
    _limited = True
    dispose_engines()


def _options() -> str:
    """Return the options of a new connection: the tool's own, and the server's ceilings once they are on."""
    if not _limited:
        return CONNECTION_OPTIONS
    return f"{CONNECTION_OPTIONS} -c statement_timeout={STATEMENT_TIMEOUT_MS} -c lock_timeout={LOCK_TIMEOUT_MS}"

_ENGINES: dict[str, tuple[Engine, sessionmaker]] = {}
_LOCK = threading.Lock()


def _factory() -> tuple[Engine, sessionmaker]:
    """Return the engine and session factory of the configured database, made once per url.

    The tests switch urls, which is why the cache is keyed by it.
    """
    url = config.database_url()
    with _LOCK:
        if url not in _ENGINES:
            engine = create_engine(url, pool_pre_ping=True, pool_size=CONNECTIONS_KEPT, max_overflow=CONNECTIONS_MORE,
                                   pool_timeout=CONNECTION_WAIT_SECONDS, connect_args={"options": _options()})
            _ENGINES[url] = (engine, sessionmaker(bind=engine, expire_on_commit=False))
        return _ENGINES[url]


def get_engine() -> Engine:
    """Return the engine of the configured database."""
    return _factory()[0]


def new_session() -> Session:
    """Return a session with no scope yet — the caller declares one (scope.py) before touching a project table."""
    return _factory()[1]()


def dispose_engines() -> None:
    """Close every engine, on server stop and at the end of each test."""
    with _LOCK:
        for engine, _ in _ENGINES.values():
            engine.dispose()
        _ENGINES.clear()
