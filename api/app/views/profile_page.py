"""The profile's page: the person signed in, with the two facts projects holds beside it."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.projects import registry
from app.identity.models import Account
from app.identity.shapes import MeOut
from app.identity import accounts


def me_out(session: Session, projects_session: Session, account: Account, now: datetime) -> MeOut:
    """Return the person signed in, with the project they opened last and the count of their projects.

    The last project is read with its membership, a project table, so it is read in `projects_session`, one that sees
    every project; `session` stays outside every project, where `scope.py` refuses a project table.
    """
    return accounts.me_out(session, account, registry.last_project_slug(projects_session, account),
                           registry.my_project_count(projects_session, account), now)
