"""The tests' PostgreSQL: one template database per run, and a fresh copy of it for each test.

Everything happens on `test-db`, the container no real data lives on. Every database name carries this process id, so
two processes on one machine never touch each other's databases, and a process keeps one connection open under its own
name while it lives: that connection is what tells another process's clean-up the databases are not leftovers. Under
pytest-xdist every worker is such a process.
"""
import itertools
import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

PREFIX = f"relayqa_t_{os.getpid()}_"
TEMPLATE = f"{PREFIX}template"
# The name this process's open connection carries; a database belongs to the process whose name starts it.
PROCESS = PREFIX.rstrip("_")
# The server setting `test-db` is started with (compose.dev.yaml): a server that does not carry it on is not the tests'.
TEST_SERVER_SETTING = "relayqa.test_db"
_counter = itertools.count(1)
_alive: list = []


def admin_url() -> str:
    """Return the maintenance connection from RELAYQA_TEST_DATABASE_URL, once its server says it is `test-db`.

    Stops the whole run when the variable is missing or its server is not the tests'.
    """
    from app.infrastructure.config import load_env_file

    load_env_file()
    url = os.environ.get("RELAYQA_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.exit("RELAYQA_TEST_DATABASE_URL is not set: copy .env.example to .env", returncode=2)
    _require_test_server(url)
    return url


def _require_test_server(url: str) -> None:
    """Stop the run unless the server carries TEST_SERVER_SETTING on; the read changes nothing on any server.

    The suite drops the databases it finds idle, so it runs only on a server that says it is the tests': refusing one
    known wrong server lets every other through, a contributor's own PostgreSQL among them.
    """
    engine = _admin_engine(url)
    try:
        with engine.connect() as conn:
            value = conn.execute(text("SELECT current_setting(:name, true)"), {"name": TEST_SERVER_SETTING}).scalar()
    except Exception as exc:  # the first connection of a run
        _stop_if_server_is_down(exc)
        raise
    finally:
        engine.dispose()
    if value != "on":
        pytest.exit(f"RELAYQA_TEST_DATABASE_URL points at a server that is not the tests' test-db (no "
                    f"{TEST_SERVER_SETTING}=on): docker compose -f compose.dev.yaml up -d test-db", returncode=2)


def url_for(admin: str, name: str) -> str:
    """Return the url of another database on the same server."""
    return make_url(admin).set(database=name).render_as_string(hide_password=False)


def _admin_engine(admin: str, application_name: str = "relayqa_t_admin"):
    """Return an autocommit engine on the maintenance connection, giving up after 5 seconds.

    The wait is short because Docker Desktop on Windows accepts the connection to a stopped container's published port
    and then hangs, so only a timeout tells that the server is down.
    """
    return create_engine(admin, isolation_level="AUTOCOMMIT",
                         connect_args={"connect_timeout": 5, "application_name": application_name})


def _stop_if_server_is_down(exc: Exception) -> None:
    """Stop the whole run with a clear message when the error means the server cannot be reached."""
    message = str(exc).lower()
    if "connection refused" in message or "could not connect" in message or "timeout expired" in message:
        pytest.exit("PostgreSQL is not running: docker compose -f compose.dev.yaml up -d test-db", returncode=2)


def execute_admin(admin: str, *statements: str) -> None:
    """Run statements outside a transaction, since CREATE and DROP DATABASE refuse one.

    Stops the whole run with a clear message when the server cannot be reached.
    """
    engine = _admin_engine(admin)
    try:
        with engine.connect() as conn:
            for statement in statements:
                conn.execute(text(statement))
    except Exception as exc:  # the most common cause is a stopped container, so say so first
        _stop_if_server_is_down(exc)
        raise
    finally:
        engine.dispose()


def keep_process_alive(admin: str) -> None:
    """Open the connection that marks this process as alive, and hold it until `release_process`.

    It carries the process's name as its application name and touches no database but `postgres`. A process that dies
    takes its connection with it, so its databases become leftovers for the next process.
    """
    engine = _admin_engine(admin, application_name=PROCESS)
    try:
        _alive.append((engine, engine.connect()))
    except Exception as exc:  # the first connection of a run
        engine.dispose()
        _stop_if_server_is_down(exc)
        raise


def release_process() -> None:
    """Close the connection `keep_process_alive` holds; this process's databases are leftovers from then on."""
    while _alive:
        engine, conn = _alive.pop()
        conn.close()
        engine.dispose()


def stale_databases(admin: str) -> list[str]:
    """Return the harness's databases no live process owns.

    A database is the harness's when its name has the form `relayqa_t_<process id>_`; any other, the kept large project
    among them, is never returned. It is owned while a connection is open on it, or while a process is alive whose name
    starts its own.
    """
    engine = _admin_engine(admin)
    try:
        with engine.connect() as conn:
            return list(conn.execute(text(
                "SELECT d.datname FROM pg_database d WHERE d.datname ~ '^relayqa_t_[0-9]+_' "
                "AND NOT EXISTS (SELECT 1 FROM pg_stat_activity a WHERE a.datname = d.datname) "
                "AND NOT EXISTS (SELECT 1 FROM pg_stat_activity a WHERE a.application_name ~ '^relayqa_t_[0-9]+$' "
                "AND starts_with(d.datname, a.application_name || '_'))")).scalars().all())
    finally:
        engine.dispose()


def create_template(admin: str) -> str:
    """Mark this process alive, drop what a dead process left, create its empty template, and return the url.

    Another process alive at the same moment, a pytest-xdist worker included, keeps its databases.
    """
    keep_process_alive(admin)
    try:
        leftovers = stale_databases(admin)
    except Exception as exc:
        _stop_if_server_is_down(exc)
        raise
    execute_admin(admin, *[f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)' for name in leftovers],
                  f'CREATE DATABASE "{TEMPLATE}"')
    return url_for(admin, TEMPLATE)


def clone(admin: str, template: str = TEMPLATE) -> tuple[str, str]:
    """Create a fresh database copied from a template, this process's own by default, and return its name and url.

    A template must have no open connection while it is copied.
    """
    name = f"{PREFIX}{next(_counter)}"
    execute_admin(admin, f'CREATE DATABASE "{name}" TEMPLATE "{template}"')
    return name, url_for(admin, name)


def drop(admin: str, name: str) -> None:
    """Drop a database even if a connection is still open on it."""
    execute_admin(admin, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
