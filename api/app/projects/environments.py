"""The project's environments: the list its owners keep."""
from psycopg.errors import ForeignKeyViolation
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.errors import DomainError
from app.projects.models import Environment
from app.identity.models import Person
from app.projects.shapes import Ref


def list_environments(session: Session) -> list[Environment]:
    """Return the project's environments, active and disabled, in their order."""
    return list(session.scalars(select(Environment).order_by(Environment.sort_order, Environment.id)))


def active_environments(session: Session) -> list[Ref]:
    """Return the project's active environments in their order, by id and name: one query (the frame's)."""
    rows = session.execute(select(Environment.id, Environment.name).where(Environment.is_active.is_(True))
                           .order_by(Environment.sort_order, Environment.id)).all()
    return [Ref(id=row_id, name=name) for row_id, name in rows]


def get_environment(session: Session, environment_id: int) -> Environment:
    """Return the environment with this id.

    Raises:
        DomainError: ENVIRONMENT_NOT_FOUND when the project has no environment with that id.
    """
    environment = session.get(Environment, environment_id)
    if environment is None:
        raise DomainError("ENVIRONMENT_NOT_FOUND", environment_id=environment_id)
    return environment


def get_environments(session: Session, environment_ids: list[int]) -> list[Environment]:
    """Return the environments with these ids, in the order given, each once, in one query.

    Raises:
        DomainError: ENVIRONMENT_NOT_FOUND for the first id the project has no environment with.
    """
    wanted = list(dict.fromkeys(environment_ids))
    found = {e.id: e for e in session.scalars(select(Environment).where(Environment.id.in_(wanted)))}
    missing = next((environment_id for environment_id in wanted if environment_id not in found), None)
    if missing is not None:
        raise DomainError("ENVIRONMENT_NOT_FOUND", environment_id=missing)
    return [found[environment_id] for environment_id in wanted]


def _checked_name(session: Session, name: str, exclude_id: int | None) -> str:
    """Return the name trimmed, once it is known to be there and free in the project, whatever its letter case.

    The database compares `lower(name)` (the unique index), so the check compares the same.

    Raises:
        DomainError: ENVIRONMENT_NAME_REQUIRED, ENVIRONMENT_NAME_TAKEN by another environment than `exclude_id`.
    """
    trimmed = name.strip()
    if not trimmed:
        raise DomainError("ENVIRONMENT_NAME_REQUIRED")
    taken = select(Environment.id).where(func.lower(Environment.name) == func.lower(trimmed))
    if exclude_id is not None:
        taken = taken.where(Environment.id != exclude_id)
    if session.scalar(taken.limit(1)) is not None:
        raise DomainError("ENVIRONMENT_NAME_TAKEN", name=trimmed)
    return trimmed


def add_environment(session: Session, done_by: Person, name: str) -> Environment:
    """Add an environment at the end of the list."""
    trimmed = _checked_name(session, name, None)
    last = session.scalar(select(func.max(Environment.sort_order))) or 0
    environment = Environment(name=trimmed, sort_order=last + 1, created_by=done_by.id)
    session.add(environment)
    session.flush()
    return environment


def rename_environment(session: Session, environment_id: int, name: str) -> Environment:
    """Give the environment another name."""
    environment = get_environment(session, environment_id)
    environment.name = _checked_name(session, name, environment.id)
    session.flush()
    return environment


def move_environment(session: Session, environment_id: int, before_id: int | None) -> list[Environment]:
    """Put the environment before another one (at the end for None), renumber the list 1, 2, 3… and return it."""
    environment = get_environment(session, environment_id)
    if before_id is not None:
        get_environment(session, before_id)
    everyone = list_environments(session)
    others = [e for e in everyone if e.id != environment.id]
    if before_id is None:
        index = len(others)
    elif before_id == environment.id:
        index = everyone.index(environment)  # before itself: it stays where it is
    else:
        index = [e.id for e in others].index(before_id)
    others.insert(index, environment)
    for order, each in enumerate(others, start=1):
        each.sort_order = order
    session.flush()
    return others


def set_environment_active(session: Session, environment_id: int, active: bool) -> Environment:
    """Disable the environment or enable it again."""
    environment = get_environment(session, environment_id)
    environment.is_active = active
    session.flush()
    return environment


def delete_environment(session: Session, environment_id: int) -> None:
    """Delete the environment's row. The others keep their numbers: the order is by `sort_order`, gaps and all.

    Raises:
        DomainError: ENVIRONMENT_IN_USE when a row refers to the environment.
    """
    environment = get_environment(session, environment_id)
    savepoint = session.begin_nested()
    try:
        with savepoint:
            session.delete(environment)
            session.flush()
    except IntegrityError as error:
        if not isinstance(error.orig, ForeignKeyViolation):
            raise
        raise DomainError("ENVIRONMENT_IN_USE") from error
