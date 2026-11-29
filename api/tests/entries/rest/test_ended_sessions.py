"""The server's run of the delete of ended and expired sessions: at its start.

The delete itself is in `tests/commands/test_accounts.py`.
"""
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import main
from app.identity import commands as commands_identity
from app.infrastructure.sessions import outside_projects
from tests.account_snapshot import OMAR_EMAIL, accounts_admin, accounts_admin_snapshot, database_template
from tests.build import PASSWORD
from tests.commands.conftest import proved


def test_the_server_deletes_the_ended_sessions_at_start(build, accounts_admin):
    # Mutation: drop `ended_sessions` from `main.DAILY_JOBS`; this goes red.
    ended = build.sign_in(OMAR_EMAIL, PASSWORD).token
    commands_identity.sign_out(proved(ended))
    with outside_projects() as session:
        opened = session.execute(text("SELECT count(*) FROM sessions")).scalar_one()
    with TestClient(main.create_app(serve_web=False)):
        pass
    with outside_projects() as session:
        left = session.execute(text("SELECT count(*) FROM sessions")).scalar_one()
    assert left == opened - 1
