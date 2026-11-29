"""The server's ceilings on one statement and on one lock wait: only the server's
connections hold them."""
from app.infrastructure import db


def test_the_command_line_keeps_no_ceiling(monkeypatch):
    # Mutation: `db._options` leaves out the check of `_limited`, so the command line gets the ceilings too; this fails.
    monkeypatch.setattr(db, "_limited", False)
    assert "statement_timeout" not in db._options() and "lock_timeout" not in db._options()
    db.limit_statements()
    assert f"statement_timeout={db.STATEMENT_TIMEOUT_MS}" in db._options()
    assert f"lock_timeout={db.LOCK_TIMEOUT_MS}" in db._options()
