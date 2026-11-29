"""The demo project's refusal: a tool that holds a project is refused before anything is written."""
from sqlalchemy import text

from app import cli


def _rows(raw_db) -> dict[str, int]:
    """Return the row count of every table of the database."""
    raw_db.rollback()
    tables = raw_db.execute(text(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name")).scalars()
    return {name: raw_db.execute(text(f'SELECT count(*) FROM "{name}"')).scalar() for name in tables}


def test_a_refused_demo_writes_no_row(build, raw_db):
    before = _rows(raw_db)
    assert before["projects"] == 1
    assert cli.main(["demo"]) == 1
    assert _rows(raw_db) == before
