"""The large project kept on `test-db` as a template, built again only when what it is built from changes.
"""
import hashlib
import json
import os
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy import text

from tests import pg

KEPT = "relayqa_kept_large"
KEPT_LOCK = 72510006  # its own key: test_every_advisory_lock_key_is_its_own reads every *_LOCK in app and tests
# What the build is made of: its own file, and `tests/build.py`, whose commands and defaults write its rows.
BUILD_FILES = (Path(__file__).with_name("large_project.py"), Path(__file__).parent.parent / "build.py")
# The tables the build writes act by act, through the commands: the ones whose rows interleave.
WRITTEN_ACT_BY_ACT = ("tickets", "timeline_events", "notifications")


def build_key(files: tuple[Path, ...] = BUILD_FILES) -> str:
    """Return the sha256 of the build's files: a change to any of them builds the project again.

    Their line ends are read as LF: a checkout or an editor that writes CRLF changes no build.
    """
    digest = hashlib.sha256()
    for file in files:
        digest.update(hashlib.sha256(file.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def kept(admin: str, build: Callable[[], dict], key: str, name: str = KEPT, data_dir: Path | None = None) -> dict:
    """Return the ids of the kept project `name`, after reusing, upgrading or building it; print which.

    Under KEPT_LOCK on one admin connection held to the end. `key` is `build_key()`; tests pass their own.
    """
    engine = pg._admin_engine(admin, "relayqa_t_kept")
    try:
        with engine.connect() as lock:
            lock.execute(text("SELECT pg_advisory_lock(:k)"), {"k": KEPT_LOCK})
            try:
                return _kept(admin, lock, build, key, name, data_dir)
            finally:
                lock.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": KEPT_LOCK})
    finally:
        engine.dispose()


def _kept(admin, lock, build, key, name, data_dir) -> dict:
    """Choose the path, take it, reconcile what it gives, keep it and print the line; under the lock."""
    from app.infrastructure.migrate import head

    found = lock.execute(text("SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = :name"),
                         {"name": name}).scalar()
    comment = json.loads(found) if found else None
    if os.environ.get("RELAYQA_PERF_REBUILD") == "1" or comment is None or comment["build"] != key:
        path = "build"
    else:
        path = "upgrade" if comment["revision"] != head() else "reuse"
    started = time.perf_counter()
    work, ids = _take(admin, path, build, name, comment, data_dir)
    url = pg.url_for(admin, work or name)
    differ = _differences(url)
    if differ and path != "build":
        print(f"\nthe kept project differs from the rules ({len(differ)} rows): built again")
        if work:
            pg.drop(admin, work)
        path, started = "build", time.perf_counter()
        work, ids = _take(admin, path, build, name, comment, data_dir)
        differ = _differences(pg.url_for(admin, work))
    if differ:
        pytest.fail(f"the large project's build differs from the rules (key, stored, by the rules): {differ[:5]}")
    if work:
        _keep(admin, work, name, {"revision": head(), "build": key, "ids": ids})
    seconds = time.perf_counter() - started
    line = {"reuse": f"reused (revision {head()})",
            "upgrade": f"upgraded from {comment and comment['revision']} to {head()} in {seconds:.0f}s",
            "build": f"built in {seconds:.0f}s"}[path]
    print(f"\nthe large project: {line}")
    return ids


def _take(admin, path, build, name, comment, data_dir) -> tuple[str | None, dict]:
    """Return (the working copy to keep, None on a reuse; the ids) after the path's work."""
    if path == "build":
        work, url = pg.clone(admin)  # the empty migrated template of this run
        ids = _built(url, build, data_dir)
        _order(url)
        _compact(url)
        return work, ids
    if path == "upgrade":
        from app.infrastructure import migrate
        from app.infrastructure.db import dispose_engines

        work, url = pg.clone(admin, name)
        try:
            migrate.upgrade_to_head(url)
        finally:
            dispose_engines()
        _compact(url)
        return work, comment["ids"]
    return None, comment["ids"]


def _order(url: str) -> None:
    """Write the tables a build writes act by act again in the order of their ids.

    A fresh build's rows alternated between two pages, and a read by time took 4,183 buffers for 103. The budget measures the code's work, not where a build's rows fell.
    """
    from sqlalchemy import create_engine

    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            for table in WRITTEN_ACT_BY_ACT:
                conn.execute(text(f"CLUSTER {table} USING pk_{table}"))
    finally:
        engine.dispose()


def _compact(url: str) -> None:
    """Write every table of a new copy again, with no dead row, and read its statistics again.

    The budget measures the code's work, not what an upgrade left. A fresh build leaves the same. A plain
    VACUUM keeps the pages, so a full one; and a plain one after it, since the full one marks no page all-visible and
    the reads that answer from an index alone read the table again (the admin's projects: 19,373 buffers against
    7,231).
    """
    from sqlalchemy import create_engine

    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text("VACUUM (FULL)"))
            conn.execute(text("VACUUM (ANALYZE)"))
    finally:
        engine.dispose()


def _built(url: str, build: Callable[[], dict], data_dir: Path | None) -> dict:
    """Run the build with RELAYQA_DATABASE_URL and RELAYQA_DATA_DIR pointed at the copy, and return what it returns.

    With the server's ceilings off: the build's bulk statements run long on purpose.
    """
    from app.infrastructure import db

    saved = {key: os.environ.get(key) for key in ("RELAYQA_DATABASE_URL", "RELAYQA_DATA_DIR")}
    ceilings = db.STATEMENT_TIMEOUT_MS, db.LOCK_TIMEOUT_MS
    os.environ["RELAYQA_DATABASE_URL"] = url
    if data_dir is not None:
        os.environ["RELAYQA_DATA_DIR"] = str(data_dir)
    db.STATEMENT_TIMEOUT_MS = db.LOCK_TIMEOUT_MS = 0
    try:
        return build()
    finally:
        db.dispose_engines()  # a template is copied only while no connection is open on it
        db.STATEMENT_TIMEOUT_MS, db.LOCK_TIMEOUT_MS = ceilings
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _differences(url: str) -> list:
    """Return the rows where the stored state, balances or patterns are not what the rules give; none on a database below.

    The engine is disposed at the end, since a template refuses a copy while a connection is open.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.infrastructure.db import CONNECTION_OPTIONS
    from app.infrastructure.scope import scope_unscoped
    from app.transfer import reconciliation
    from app.rounds import state

    engine = create_engine(url, connect_args={"options": CONNECTION_OPTIONS})
    try:
        with Session(engine) as session:
            if session.execute(text("SELECT to_regclass('check_states')")).scalar() is None:
                return []
            session.execute(text("SET statement_timeout = 0"))
            if session.execute(text("SELECT to_regclass('check_patterns')")).scalar() is None:
                # a database from before the stored patterns holds none to compare
                return state.differences(scope_unscoped(session)) + state.balance_differences(session)
            found = reconciliation.differences(scope_unscoped(session))
        return [row for rows in found.values() for row in rows]
    finally:
        engine.dispose()


def _keep(admin: str, work: str, name: str, comment: dict) -> None:
    """Put the copy `work` in the place of `name`, flagged a template, with the comment that says what it is."""
    engine = pg._admin_engine(admin)
    try:
        with engine.connect() as conn:
            exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}).scalar()
    finally:
        engine.dispose()
    replaced = [f'ALTER DATABASE "{name}" IS_TEMPLATE false',
                f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'] if exists else []
    said = json.dumps(comment).replace("'", "''")
    pg.execute_admin(admin, *replaced, f'ALTER DATABASE "{work}" RENAME TO "{name}"',
                     f'ALTER DATABASE "{name}" IS_TEMPLATE true', f"COMMENT ON DATABASE \"{name}\" IS '{said}'")
