"""Whose work an act is, and whether a thing another holds is free to work on.

An agent's work is its owner's. A thing is free for a person when no one holds it, it is their work, or its
holder is away.
"""
from collections.abc import Collection

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.infrastructure.errors import DomainError
from app.projects.availability import away_ids


def worker_id(person: Person) -> int:
    """Return whose work a person's act is: their own, or an agent's owner's (an agent's work is its owner's)."""
    return person.owner_id or person.id


def is_mine(holder_id: int | None, person: Person) -> bool:
    """Return whether a thing held by this holder is the person's work: theirs, or an agent's owner's (`worker_id`)."""
    return holder_id is not None and holder_id == worker_id(person)


def same_work(person: Person):
    """Return a select of the people whose acts are the person's work: `worker_id` read over the people's rows.

    A human's: them and their agents; an agent's: its owner and the owner's agents, itself among them.
    It is `worker_id` written in SQL, kept beside it so the rule has one place.
    """
    return select(Person.id).where(func.coalesce(Person.owner_id, Person.id) == worker_id(person))


def is_free(session: Session, holder_id: int | None, person: Person, away: Collection[int] | None = None) -> bool:
    """Return whether the person may work on a thing held by this holder.

    Free: no one holds it, it is the person's work (`is_mine`), or the holder is away. A caller that asks for many
    things passes `away`, the ids it read once, so no ask is a query of its own.
    """
    if holder_id is None or is_mine(holder_id, person):
        return True
    return holder_id in (away_ids(session) if away is None else away)


def require_free(session: Session, holder_id: int | None, person: Person) -> None:
    """Refuse an act of the work on a thing another available person holds (a queue is locked to its person).

    Free: no one holds it, the person themself does, or its holder is away.

    Raises:
        DomainError: HELD_BY_ANOTHER, naming the holder.
    """
    if is_free(session, holder_id, person):
        return
    raise DomainError("HELD_BY_ANOTHER", name=session.get(Person, holder_id).name)
