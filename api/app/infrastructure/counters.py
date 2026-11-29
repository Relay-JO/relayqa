"""Race-free numbering per project.

take() hands out the next number with one INSERT … ON CONFLICT DO UPDATE … RETURNING: the row lock makes a second writer
wait for the first one's transaction, and a rolled-back transaction gives its number back. peek() only reads, for
showing the next code without spending it.
"""
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.models import ProjectCounter
from app.infrastructure.scope import PROJECT_KEY, ProjectScopeMissingError

# The counter of a project's round numbers.
ROUND_SCOPE = "round"

# Fill a project's counters from the codes and numbers that exist. Three statements, each limited to the
# project in :project_id. A code of another shape than prefix-number needs no counter, and must not make ::int stop the
# statement.
REBUILD_STATEMENTS = (
    """
    INSERT INTO project_counters (project_id, scope, last_value)
    SELECT project_id, 'ticket:' || split_part(code, '-', 1), max(split_part(code, '-', 2)::int)
    FROM tickets WHERE project_id = :project_id AND code ~ '^[A-Z0-9]+-[0-9]+$'
    GROUP BY project_id, split_part(code, '-', 1)
    """,
    """
    INSERT INTO project_counters (project_id, scope, last_value)
    SELECT project_id, 'check:' || split_part(code, '-', 1), max(split_part(code, '-', 2)::int)
    FROM checks WHERE project_id = :project_id AND code ~ '^[A-Z0-9]+-[0-9]+$'
    GROUP BY project_id, split_part(code, '-', 1)
    """,
    """
    INSERT INTO project_counters (project_id, scope, last_value)
    SELECT project_id, 'round', max(number) FROM rounds WHERE project_id = :project_id GROUP BY project_id
    """,
)


def ticket_scope(prefix: str) -> str:
    """Return the counter of one ticket kind's codes, such as ticket:BUG, from the kind's prefix."""
    return f"ticket:{prefix}"


def check_scope(prefix: str) -> str:
    """Return the counter of one section's check codes, such as check:USR, from the section's prefix."""
    return f"check:{prefix}"


def _project_id(session: Session) -> int:
    """Return the project of a scoped session.

    Raises:
        ProjectScopeMissingError: when the session declared no project.
    """
    project_id = session.info.get(PROJECT_KEY)
    if project_id is None:
        raise ProjectScopeMissingError("numbers are taken in a project's session")
    return project_id


def take(session: Session, scope: str) -> int:
    """Spend and return the next number of a scope: 1 for a new scope.

    The project comes from the session alone: an INSERT does not pass through the automatic project condition.
    """
    stmt = (insert(ProjectCounter)
            .values(project_id=_project_id(session), scope=scope, last_value=1)
            .on_conflict_do_update(index_elements=["project_id", "scope"],
                                   set_={"last_value": ProjectCounter.last_value + 1})
            .returning(ProjectCounter.last_value))
    return session.execute(stmt).scalar_one()


def take_many(session: Session, wanted: dict[str, int]) -> dict[str, int]:
    """Spend `wanted[scope]` numbers of each scope in one statement and return each scope's last number.

    The scopes are written sorted, so two writers meet their rows in one order.
    """
    project_id = _project_id(session)
    stmt = insert(ProjectCounter).values([{"project_id": project_id, "scope": scope, "last_value": wanted[scope]}
                                          for scope in sorted(wanted)])
    stmt = (stmt.on_conflict_do_update(index_elements=["project_id", "scope"],
                                       set_={"last_value": ProjectCounter.last_value + stmt.excluded.last_value})
            .returning(ProjectCounter.scope, ProjectCounter.last_value))
    return {scope: last for scope, last in session.execute(stmt)}


def peek(session: Session, scope: str) -> int:
    """Return the number the next take() would give, without spending it."""
    last = session.scalar(select(ProjectCounter.last_value).where(ProjectCounter.scope == scope))
    return (last or 0) + 1


def code(prefix: str, number: int) -> str:
    """Return a code from a prefix and a number, as every code is written: BUG-008."""
    return f"{prefix}-{number:03d}"


def rebuild(session: Session) -> None:
    """Delete the project's counters and fill them again from the codes and numbers that exist.

    Used after an import, which brings rows with their codes but not the counters.
    """
    project_id = _project_id(session)
    session.execute(delete(ProjectCounter).where(ProjectCounter.project_id == project_id))
    for statement in REBUILD_STATEMENTS:
        session.execute(text(statement), {"project_id": project_id})
