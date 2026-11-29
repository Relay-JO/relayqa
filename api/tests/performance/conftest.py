"""The large project, kept on `test-db` and copied for every test of the folder."""
from contextlib import contextmanager

import pytest

from tests.performance import kept
from tests.performance.large_project import build

# The budget reads pages through the app and sets a copy's ceilings by hand: it takes the entries' client and the
# database layer's connection, each defined once there.
from tests.database.conftest import raw_db
from tests.entries.conftest import client

# Every statement of a copy stops after this: a page over its budget fails in seconds, not in minutes.
STATEMENT_TIMEOUT_MS = 2000


@pytest.fixture(scope="session")
def large(pg_admin, pg_template, tmp_path_factory):
    """Return the kept large project's name and ids: reused, upgraded or built (kept.py)."""
    ids = kept.kept(pg_admin, build, kept.build_key(), data_dir=tmp_path_factory.mktemp("large-data"))
    return kept.KEPT, ids


@pytest.fixture
def database_template(large):
    """Copy each test's database from the large project, in place of the empty template."""
    return large[0]


@pytest.fixture
def ids(large):
    """Return the ids the pages of the large project are read with."""
    return large[1]


@pytest.fixture
def timed_out(raw_db, database, monkeypatch):
    """Stop every statement of this test's copy after STATEMENT_TIMEOUT_MS, for the connections opened from now on.

    The server's own ceiling is set to the same, for the connections the app opens.
    """
    from sqlalchemy import text

    from app.infrastructure.db import dispose_engines

    name = database.rsplit("/", 1)[-1]
    raw_db.execute(text(f'ALTER DATABASE "{name}" SET statement_timeout = {STATEMENT_TIMEOUT_MS}'))
    raw_db.commit()
    monkeypatch.setattr("app.infrastructure.db.STATEMENT_TIMEOUT_MS", STATEMENT_TIMEOUT_MS)
    dispose_engines()  # the app's pooled connections were opened before the setting


@pytest.fixture
def buffers(pg_admin, database):
    """Return a counter of the shared buffers this test's copy touches inside a block.

    `pg_stat_statements` is cluster-wide: it is read from the maintenance connection and kept to the copy by its oid.
    The reset and the read are the admin's statements, in the maintenance database: they are not counted. The copy
    plans every statement for its values: a statement prepared after its fifth run on a connection may take a generic
    plan, and the round page's buffers moved 12.8% by the reads sent before it.
    """
    from psycopg.errors import ObjectNotInPrerequisiteState
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    from app.infrastructure.db import dispose_engines
    from tests import pg

    engine = pg._admin_engine(pg_admin, "relayqa_t_buffers")
    name = database.rsplit("/", 1)[-1]
    with engine.connect() as admin:
        admin.execute(text("CREATE EXTENSION IF NOT EXISTS pg_stat_statements"))  # a test-db made again has none
        oid = admin.scalar(text("SELECT oid FROM pg_database WHERE datname = :name"), {"name": name})
        admin.execute(text(f'ALTER DATABASE "{name}" SET plan_cache_mode = force_custom_plan'))
        dispose_engines()  # the app's pooled connections were opened before the setting

        dropped = text("SELECT dealloc FROM pg_stat_statements_info")

        @contextmanager
        def counted():
            total = [0]
            try:
                admin.execute(text("SELECT pg_stat_statements_reset(0, :oid, 0)"), {"oid": oid})
            except DBAPIError as error:  # the library loads at the server's start alone
                if isinstance(error.orig, ObjectNotInPrerequisiteState):
                    pytest.fail("test-db has no pg_stat_statements: see compose.dev.yaml (performance ticket 18c)")
                raise
            before = admin.scalar(dropped)
            yield total
            total[0] = int(admin.scalar(text("SELECT coalesce(sum(shared_blks_hit + shared_blks_read), 0)"
                                             " FROM pg_stat_statements WHERE dbid = :oid"), {"oid": oid}))
            # The view holds pg_stat_statements.max entries over every database: another run's copies can push this
            # copy's out while it counts, and a count too low passes. A count with entries dropped fails instead.
            if admin.scalar(dropped) != before:
                pytest.fail("pg_stat_statements dropped entries while counting: another test run on test-db filled"
                            " it; run the budget alone (performance ticket 18c)")

        yield counted
    engine.dispose()
