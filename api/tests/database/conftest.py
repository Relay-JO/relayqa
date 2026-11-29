"""The database tests' fixtures: a connection outside the app, and the closed round's count by its log, read past the
commands."""
from datetime import datetime

import pytest
from sqlalchemy import create_engine, select

from app.infrastructure.sessions import across_projects
from app.checks.models import Check
from app.rounds.progress import counted_at_close
from app.rounds.state import balance_differences


@pytest.fixture
def raw_db(database):
    """Return a plain connection to this test's database, outside the app: for what the database itself refuses."""
    engine = create_engine(database)
    with engine.connect() as conn:
        yield conn
    engine.dispose()


def codes_counted_at_close(round_id: int, closed_at: datetime) -> list[str]:
    """Return the codes of the checks a closed round counted at its close, by its check log, in order.

    The state rebuild's engine query: no command's answer shows a closed round's checks read from the log later, so
    the tests of commands/ and database/ call it here, once. It also asserts the stored state balances the history.
    """
    with across_projects() as session:
        codes = session.scalars(select(Check.code).where(counted_at_close(round_id, "tree", closed_at))
                                .order_by(Check.code)).all()
        assert balance_differences(session) == []
    return codes
