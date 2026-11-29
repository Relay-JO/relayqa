"""What the database refuses of environments by itself: two names of a project that differ in capitals alone."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

INSERT = text("INSERT INTO environments (project_id, name, is_active, sort_order, created_at, created_by) "
              "SELECT project_id, :name, true, 9, now(), created_by FROM environments LIMIT 1")


def test_the_database_refuses_two_names_that_differ_in_capitals_alone(build, raw_db):
    # The engine's check is one mechanism; the unique index on lower(name) is the other, so a race between two
    # requests cannot put both in.
    build.environment("Chrome")
    with pytest.raises(IntegrityError):
        raw_db.execute(INSERT, {"name": "CHROME"})


def test_the_database_takes_a_name_no_environment_of_the_project_has(build, raw_db):
    build.environment("Chrome")
    assert raw_db.execute(INSERT, {"name": "Firefox"}).rowcount == 1
