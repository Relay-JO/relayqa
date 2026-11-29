"""What the database refuses of the security log by itself, and what the retention deletes from it.

An aged row is written by SQL here alone: no command writes an event 91 days old, and the table's trigger compares with
the database's own `now()`, so the retention's `now=` cannot age a row.
"""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.infrastructure import commands as commands_infrastructure


def _add_row(raw_db, age: str, event_type: str = "sign_in") -> None:
    """Insert a row of this age (a PostgreSQL interval) and commit it."""
    raw_db.execute(text("INSERT INTO security_events (at, event_type) VALUES (now() - cast(:age as interval), :type)"),
                   {"age": age, "type": event_type})
    raw_db.commit()


def _types(raw_db) -> list[str]:
    """Return the event types the table holds, oldest first."""
    raw_db.rollback()  # a read that follows another process's commit starts a new transaction
    return [row[0] for row in raw_db.execute(text("SELECT event_type FROM security_events ORDER BY id")).all()]


@pytest.mark.parametrize("statement", ["UPDATE security_events SET event_type = 'sign_out'",
                                       "DELETE FROM security_events", "TRUNCATE security_events"],
                         ids=["update", "delete", "truncate"])
def test_security_log_cannot_be_edited(raw_db, statement):
    _add_row(raw_db, "0 days")
    with pytest.raises(IntegrityError):
        raw_db.execute(text(statement))
    raw_db.rollback()
    assert _types(raw_db) == ["sign_in"]


def test_an_old_row_cannot_be_edited_either(raw_db):
    # the retention's delete is the one change allowed to an old row: an update is refused at any age
    _add_row(raw_db, "200 days")
    with pytest.raises(IntegrityError):
        raw_db.execute(text("UPDATE security_events SET event_type = 'sign_out'"))
    raw_db.rollback()


def test_rows_older_than_90_days_are_removed(raw_db):
    _add_row(raw_db, "91 days")
    assert commands_infrastructure.delete_expired_events() == 1
    assert _types(raw_db) == []


def test_a_row_of_89_days_stays(raw_db):
    _add_row(raw_db, "89 days")
    assert commands_infrastructure.delete_expired_events() == 0
    assert _types(raw_db) == ["sign_in"]


def test_the_table_refuses_a_delete_of_a_row_under_90_days(raw_db):
    _add_row(raw_db, "89 days")
    with pytest.raises(IntegrityError):  # the database holds it too: no delete reaches a row under 90 days
        raw_db.execute(text("DELETE FROM security_events"))
    raw_db.rollback()


def test_the_retention_deletes_what_is_older_than_90_days(raw_db):
    _add_row(raw_db, "91 days", "sign_out")
    _add_row(raw_db, "89 days", "sign_out")
    assert commands_infrastructure.delete_expired_events() == 1
    assert commands_infrastructure.delete_expired_events() == 0  # a second run finds nothing more
