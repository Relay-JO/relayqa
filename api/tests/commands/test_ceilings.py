"""The server's ceilings on one statement and on one lock wait: a statement stopped
by either is answered SERVER_BUSY, and only the server's connections hold them."""
import pytest
from psycopg.errors import LockNotAvailable
from sqlalchemy import func, select, text

from app.infrastructure import db
from app.infrastructure.sessions import outside_projects
from app.infrastructure.errors import DomainError
from app.projects.registry import project_id_for
from app.projects.shapes import EnvironmentIn
from app.rounds.shapes import ResultIn
from app.projects import environments as environments_engine
from app.projects.write_lock import WRITE_LOCK
from app.views import commands as commands_views
from app.workflows import record_result as workflows_record_result
from app.workflows import settings as workflows_settings


@pytest.fixture
def ceilings(database, monkeypatch):
    """Restore `db._limited` and the ceilings after the test, and close the connections opened under them."""
    monkeypatch.setattr("app.infrastructure.db._limited", db._limited)
    monkeypatch.setattr("app.infrastructure.db.STATEMENT_TIMEOUT_MS", db.STATEMENT_TIMEOUT_MS)
    monkeypatch.setattr("app.infrastructure.db.LOCK_TIMEOUT_MS", db.LOCK_TIMEOUT_MS)
    yield monkeypatch
    db.dispose_engines()


def test_a_statement_over_the_ceiling_is_answered_busy(world, ceilings):
    # Mutation: `db._options` leaves out `statement_timeout`; the statement ends, nothing is refused, and this fails.
    real = environments_engine.add_environment

    def writes_then_waits(session, done_by, name):
        """Write the environment as the engine does, then run a statement that lasts past the ceiling."""
        added = real(session, done_by, name)
        session.execute(text("SELECT pg_sleep(1)"))
        return added

    ceilings.setattr("app.projects.environments.add_environment", writes_then_waits)
    ceilings.setattr("app.infrastructure.db.STATEMENT_TIMEOUT_MS", 100)
    db.limit_statements()
    with pytest.raises(DomainError) as caught:
        with world("owner") as ctx:
            workflows_settings.add_environment(ctx, EnvironmentIn(name="Chrome"))
    assert caught.value.code == "SERVER_BUSY"
    with world("owner") as ctx:
        assert commands_views.project_settings(ctx).environments == []


def test_a_lock_wait_over_the_ceiling_is_answered_busy(build, world, project, ceilings):
    # Mutation: `db._options` leaves out `lock_timeout`; the statement ceiling stops the wait 2 s later, and the cause
    # asserted below is no longer the lock's. Both ceilings answer SERVER_BUSY, so the cause names the one under test.
    build.section(checks=["أول"])
    rnd = build.round()
    build.take(rnd.id, "USR-001")
    with outside_projects() as holder:
        alpha = project_id_for(holder, project)
    ceilings.setattr("app.infrastructure.db.LOCK_TIMEOUT_MS", 100)
    ceilings.setattr("app.infrastructure.db.STATEMENT_TIMEOUT_MS", 2000)
    db.limit_statements()
    with outside_projects() as holder:
        holder.execute(select(func.pg_advisory_xact_lock(WRITE_LOCK, alpha)))
        with pytest.raises(DomainError) as caught:
            with world("owner") as ctx:
                workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="pass"))
    assert caught.value.code == "SERVER_BUSY"
    assert isinstance(caught.value.__cause__.orig, LockNotAvailable)
    with world("owner") as ctx:
        recorded = workflows_record_result.record_result(ctx, rnd.id, "USR-001", ResultIn(result="pass"))
    assert recorded.result.result == "pass"
