"""The database sessions a command opens, and the transaction each runs in.

It also says the address a request came from, and whether its page is the tool's own.

Every session commits on a clean exit and rolls back on an error, and a statement the server's ceilings stopped is
answered as SERVER_BUSY, at both entries. A project's own world opens its session through `transaction` too.
`client_address` and `from_the_tool` are the one reading of the request's headers that both entries share.
"""
import ipaddress
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import urlsplit

from psycopg.errors import LockNotAvailable, QueryCanceled
from sqlalchemy.exc import OperationalError, TimeoutError as ConnectionWaitError
from sqlalchemy.orm import Session

from app.infrastructure import config
from app.infrastructure.db import new_session
from app.infrastructure.errors import DomainError
from app.infrastructure.scope import scope_unscoped


def client_address(forwarded: str | None, connection: str | None) -> str | None:
    """Return the address a request came from, for the security log, from its X-Forwarded-For and its connection.

    Each entry reads the two and hands them here, so REST and MCP log the same address. Behind a proxy the address is
    the last entry of X-Forwarded-For, the one the proxy added itself: the entries before it are the client's own to
    write. It is read only when the setting RELAYQA_TRUSTED_PROXY says a proxy of ours is there; otherwise the header is
    ignored, and the address is the connection's.
    """
    if config.trusted_proxy():
        last = (forwarded or "").split(",")[-1].strip()
        try:
            return str(ipaddress.ip_address(last))
        except ValueError:
            pass  # no usable address from the proxy: the connection's own is the best there is
    return connection


def from_the_tool(origin: str | None, host: str | None) -> bool:
    """Return whether a request's Origin header names the request's own Host, or the request sent no Origin.

    Each entry reads the two headers and hands them here, so REST's cookie writes and the MCP door refuse the page of
    another site by one rule. "null", the origin of a sandboxed frame or a file, names no host and is not the tool's.
    A script outside a browser sends no Origin.
    """
    return origin is None or urlsplit(origin).netloc == host


# What makes every statement of a transaction read from one snapshot: the reads built of several statements that must agree.
SNAPSHOT = {"isolation_level": "REPEATABLE READ"}


@contextmanager
def across_projects(*, snapshot: bool = False) -> Iterator[Session]:
    """Open the one session that sees every project; commit on a clean exit, roll back on an error.

    Only the reads and commands that span projects open it (`projects.commands`, and the project list inside
    `views.commands.bootstrap`). It is a new session of its own, so it never reaches a project command: `in_project`
    never returns it, and a scoped session cannot become it (`scope.py`).

    `snapshot` reads every statement from one snapshot (REPEATABLE READ), for a read built of several statements that
    must agree: My tasks and the counts of what waits for the person, wherever they are read. In READ COMMITTED each
    statement sees the commits made before it, and a save committed between two of My tasks' reads made it answer 500.
    """
    session = scope_unscoped(new_session())
    with transaction(session) as session:
        if snapshot:
            session.connection(execution_options=SNAPSHOT)
        yield session


@contextmanager
def outside_projects() -> Iterator[Session]:
    """Open a session for what belongs to no project: accounts and their sessions.

    It declares no scope, so it cannot touch a project table at all (`scope.py`); commit on a clean exit, roll back on
    an error.
    """
    with transaction(new_session()) as session:
        yield session


@contextmanager
def transaction(session: Session) -> Iterator[Session]:
    """Yield the session; commit on a clean exit, roll back on an error, and close it either way.

    A statement stopped by the server's ceilings (`db.STATEMENT_TIMEOUT_MS`, `db.LOCK_TIMEOUT_MS`), or a wait for a
    connection past `db.CONNECTION_WAIT_SECONDS`, is answered as SERVER_BUSY, at both entries.

    Raises:
        DomainError: SERVER_BUSY for a statement the server's ceilings stopped.
    """
    try:
        yield session
        session.commit()
    except OperationalError as error:
        session.rollback()
        if isinstance(error.orig, (QueryCanceled, LockNotAvailable)):
            raise DomainError("SERVER_BUSY") from error
        raise
    except ConnectionWaitError as error:
        session.rollback()
        raise DomainError("SERVER_BUSY") from error
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
