"""The server's connections: a wait past the connection ceiling is answered busy."""
import pytest
from sqlalchemy import text

from app.infrastructure import db
from app.infrastructure.sessions import across_projects, outside_projects
from app.infrastructure.errors import DomainError


@pytest.fixture
def one_connection_taken(database, monkeypatch):
    """Hold the server to one connection, taken by the test, with a short wait; give it back at the end."""
    monkeypatch.setattr(db, "CONNECTIONS_KEPT", 1)
    monkeypatch.setattr(db, "CONNECTIONS_MORE", 0)
    monkeypatch.setattr(db, "CONNECTION_WAIT_SECONDS", 0.2)
    db.dispose_engines()
    held = db.new_session()
    held.connection()
    yield held
    held.close()
    db.dispose_engines()


def test_a_wait_for_a_connection_past_its_ceiling_is_answered_busy(one_connection_taken):
    # Mutation: `sessions.transaction` without its `ConnectionWaitError` branch; this test fails by name.
    with pytest.raises(DomainError) as refused:
        with outside_projects() as session:
            session.execute(text("SELECT 1"))
    assert refused.value.code == "SERVER_BUSY"


def test_a_snapshot_waiting_for_a_connection_is_answered_busy_too(one_connection_taken):
    # Mutation: `across_projects` takes its connection before `sessions.transaction` again; this test fails by name.
    with pytest.raises(DomainError) as refused:
        with across_projects(snapshot=True):
            pass
    assert refused.value.code == "SERVER_BUSY"


def test_a_connection_given_back_is_taken_by_the_next(one_connection_taken):
    one_connection_taken.close()
    with outside_projects() as session:
        assert session.execute(text("SELECT 1")).scalar() == 1
