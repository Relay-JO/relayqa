"""The reconciliation: what the server stores beside the history, compared with the rules and written again.

Three stores follow the history, each by its own engine: a running round's check states (`state.differences`), every
round's balances (`state.balance_differences`) and each project's stability patterns
(`stability_patterns.differences`). This module is the one list of them: the command line's `rebuild-state` and its
`--check`, and the suite's comparison at the end of every test, use it. A project's counters are not here:
a counter keeps the highest number it ever gave, so filling it again from the rows could give a code twice; only an
import fills them (`transfer.import_project`). The upgrade (`app/infrastructure/migrate.py`) writes the stores its revisions need
itself.
"""
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.projects.models import Project
from app.infrastructure.scope import scope_project
from app.tickets import stability_patterns
from app.rounds import state


def differences(session: Session) -> dict[str, list]:
    """Return each store's rows that are not what the rules give, by the name the command line prints.

    `session` sees every project. Each project's patterns are read in a session of its own on the same connection, so a
    snapshot the caller opened holds for all of them.
    """
    found = {"states": state.differences(session), "balances": state.balance_differences(session), "patterns": []}
    for project in _projects(session):
        found["patterns"] += stability_patterns.differences(project)
    return found


def rebuild(session: Session) -> None:
    """Write every store again from the history, holding every project's write lock (`state.rebuild` takes it first)."""
    state.rebuild(session)
    for project in _projects(session):
        stability_patterns.rebuild(project)


def _projects(session: Session) -> Iterator[Session]:
    """Yield a session scoped to each project in turn, on the caller's connection and inside its transaction."""
    connection = session.connection()
    for project_id in session.scalars(select(Project.id).order_by(Project.id)).all():
        with Session(bind=connection) as scoped:
            yield scope_project(scoped, project_id)
            scoped.flush()
