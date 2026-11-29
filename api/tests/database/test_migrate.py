"""The startup's upgrade: one transaction under one lock, and a database at head left as it is."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.identity import commands as commands_identity
from app.identity.shapes import FirstRunIn
from app.infrastructure import config, migrate
from app.main import create_app
from app.infrastructure.migrate import head
from app.workflows import accounts as workflows_accounts
from tests.build import PASSWORD

# The advisory locks of the migrations in this database, and the sessions of this database other than the reader's.
LOCKS = ("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND objid = :key "
         "AND database = (SELECT oid FROM pg_database WHERE datname = current_database())")
OTHERS = "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()"
# The migrations' advisory lock a starter waits for.
WAITING = ("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND objid = :key AND NOT granted "
           "AND database = (SELECT oid FROM pg_database WHERE datname = current_database())")


def _version(connection):
    """Return the database's revision, or None while it holds no `alembic_version`."""
    if connection.execute(text("SELECT to_regclass('alembic_version')")).scalar_one() is None:
        connection.rollback()
        return None
    version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    connection.rollback()
    return version


def _until(connection, statement, expected, **params):
    """Read the statement until it answers `expected`, for 10 s: a backend leaves the server's lists after its client."""
    deadline = monotonic() + 10
    while monotonic() < deadline:
        seen = connection.execute(text(statement), params).scalar_one()
        connection.rollback()
        if seen == expected:
            return seen
    return seen


def _paused_upgrade(monkeypatch, fail: bool) -> tuple[list, Event, Event]:
    """Make the first upgrade wait inside the lock until released, and fail there when `fail`; later ones run."""
    upgrade, calls, entered, resume = command.upgrade, [], Event(), Event()

    def pause(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            entered.set()
            assert resume.wait(15), "the first starter was never released"
            if fail:
                raise RuntimeError("synthetic first start failure")
        upgrade(*args, **kwargs)

    monkeypatch.setattr(migrate.command, "upgrade", pause)
    return calls, entered, resume


def _two_starts(url, watch, entered, resume):
    """Start twice at once, the second while the first waits inside the lock; return the futures and who waited."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(migrate.upgrade_to_head, url)
        try:
            assert entered.wait(15), "the first starter never reached its upgrade"
            second = pool.submit(migrate.upgrade_to_head, url)
            waiting = _until(watch, WAITING, 1, key=migrate.MIGRATION_LOCK)
        finally:
            resume.set()
        first.exception(timeout=120)
        second.exception(timeout=120)
    return first, second, waiting


def test_a_second_start_waits_for_the_first_then_finds_the_database_at_head(make_database, monkeypatch):
    url = make_database("template0")
    calls, entered, resume = _paused_upgrade(monkeypatch, fail=False)
    engine = create_engine(url)
    try:
        with engine.connect() as watch:
            first, second, waiting = _two_starts(url, watch, entered, resume)
            assert (waiting, first.result(), second.result()) == (1, None, None)
            assert calls == [1]  # the second found head and ran no upgrade
            assert _version(watch) == head()
            assert _until(watch, LOCKS, 0, key=migrate.MIGRATION_LOCK) == 0
            assert _until(watch, OTHERS, 0) == 0
    finally:
        engine.dispose()


def test_a_second_start_upgrades_when_the_first_failed(make_database, monkeypatch):
    url = make_database("template0")
    calls, entered, resume = _paused_upgrade(monkeypatch, fail=True)
    engine = create_engine(url)
    try:
        with engine.connect() as watch:
            first, second, waiting = _two_starts(url, watch, entered, resume)
            assert waiting == 1
            with pytest.raises(RuntimeError, match="synthetic first start failure"):
                first.result()
            assert second.result() is None
            assert calls == [1, 1]
            assert _version(watch) == head()
            assert _until(watch, LOCKS, 0, key=migrate.MIGRATION_LOCK) == 0
            assert _until(watch, OTHERS, 0) == 0
    finally:
        engine.dispose()


def test_a_disconnected_starter_rolls_back_and_releases_its_lock(make_database, monkeypatch):
    url = make_database("template0")
    engine = create_engine(url)
    upgrade = command.upgrade
    try:
        with engine.connect() as watch:
            def disconnect(cfg, *args, **kwargs):
                upgrade(cfg, *args, **kwargs)
                connection = cfg.attributes["connection"]
                pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
                assert watch.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid}).scalar_one()
                watch.commit()
                connection.execute(text("SELECT 1"))

            with monkeypatch.context() as patch:
                patch.setattr(migrate.command, "upgrade", disconnect)
                with pytest.raises(DBAPIError):
                    migrate.upgrade_to_head(url)
            assert _version(watch) is None
            migrate.upgrade_to_head(url)
            assert _version(watch) == head()
    finally:
        engine.dispose()


def test_a_failed_upgrade_prevents_application_startup(make_database, isolated_data_dir, monkeypatch):
    url = make_database("template0")
    monkeypatch.setenv("RELAYQA_DATABASE_URL", url)
    engine = create_engine(url)
    try:
        with engine.connect() as watch:
            def interrupt(*args, **kwargs):
                raise RuntimeError("synthetic startup interruption")

            with monkeypatch.context() as patch:
                patch.setattr(migrate.command, "upgrade", interrupt)
                with pytest.raises(RuntimeError, match="synthetic startup interruption"):
                    with TestClient(create_app(serve_web=False)):
                        pytest.fail("the application reached readiness despite a failed upgrade")
            assert _version(watch) is None
            with TestClient(create_app(serve_web=False)) as client:
                assert client.get("/api/health").status_code == 200
    finally:
        engine.dispose()


def test_a_database_at_head_skips_alembic(make_database, monkeypatch):
    # Mutation (old test_migrate_recovery.py:47): delete the `before == head()` return in `migrate.upgrade_to_head`;
    # alembic runs again and `upgrades` is [1, 1].
    url = make_database("template0")
    upgrades, upgrade = [], command.upgrade

    def count(*args, **kwargs):
        upgrades.append(1)
        upgrade(*args, **kwargs)

    monkeypatch.setattr(migrate.command, "upgrade", count)
    migrate.upgrade_to_head(url)
    migrate.upgrade_to_head(url)
    assert upgrades == [1]


def test_a_new_install_holds_no_person_until_the_first_run_makes_one(database, raw_db):
    # Mutation: add an `INSERT INTO public.people` of one person at the end of the baseline's SQL; the first assert
    # fails by name.
    count = text("SELECT count(*) FROM people")
    assert raw_db.execute(count).scalar_one() == 0
    raw_db.rollback()
    commands_identity.make_setup_code()
    code = config.setup_code_file().read_text(encoding="utf-8").strip()
    workflows_accounts.create_admin(
        FirstRunIn(setup_code=code, name="Omar", email="omar@example.com", password=PASSWORD), "en")
    assert raw_db.execute(count).scalar_one() == 1
    assert raw_db.execute(text("SELECT id FROM people")).scalar_one() == 1  # the baseline's counter starts at 1
