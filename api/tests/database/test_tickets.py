"""What the database refuses of a ticket's timeline by itself: it is append-only."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest.mark.parametrize("statement", ["UPDATE timeline_events SET body = 'rewritten'",
                                       "DELETE FROM timeline_events", "TRUNCATE timeline_events CASCADE"])
def test_timeline_is_append_only_inside_the_database(build, raw_db, statement):
    build.ticket(node=build.section().id)
    with pytest.raises(IntegrityError, match="append-only"):
        raw_db.execute(text(statement))
