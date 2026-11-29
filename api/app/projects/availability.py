"""Who is Available and who is Away in a project.

A member is Away from the moment they say so, or an owner says it for them; Available again, what no one took is theirs
again. An agent has no state: it follows its owner's. The write lock is taken in the order every membership write
takes it (`write_lock`).
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identity.models import Person
from app.infrastructure.bell import notify
from app.infrastructure.errors import DomainError
from app.projects.models import Membership
from app.projects.write_lock import hold_write_lock


def _membership(session: Session, person_id: int) -> Membership:
    """Return the person's membership in the session's project, while it lasts.

    Raises:
        DomainError: MEMBER_NOT_FOUND for a person who is no member.
    """
    membership = session.scalar(select(Membership).where(Membership.person_id == person_id,
                                                         Membership.removed_at.is_(None)))
    if membership is None:
        raise DomainError("MEMBER_NOT_FOUND", person_id=person_id)
    return membership


def set_state(session: Session, person: Person, away: bool, done_by: Person, at: datetime) -> None:
    """Set a person Available or Away in the session's project; a state already set changes nothing.

    Away, their queue opens; available again, what no one took is theirs again. `done_by` is the person
    themself, or an owner setting away a person who left with no warning. An agent has no state: it follows its owner's.

    Raises:
        DomainError: AGENT_HAS_NO_STATE.
    """
    if person.kind == "agent":
        raise DomainError("AGENT_HAS_NO_STATE")
    # An all-project removal holds the gate before updating memberships; availability follows the same order.
    hold_write_lock(session)
    membership = _membership(session, person.id)
    if away and membership.away_since is None:
        membership.away_since, membership.away_set_by = at, done_by.id
    elif not away:
        membership.away_since = membership.away_set_by = None
    session.flush()


def away_ids(session: Session) -> set[int]:
    """Return the ids of the session's project's members who are away now. One query."""
    return set(session.scalars(select(Membership.person_id).where(Membership.removed_at.is_(None),
                                                                  Membership.away_since.is_not(None))))


def back_at_work(session: Session, person: Person, at: datetime) -> None:
    """Make the person available in the session's project if they are away: they act on the work.

    Nothing for a person who is available. One query.
    """
    if person.id in away_ids(session):
        set_state(session, person, False, person, at)


def set_away(session: Session, project_id: int, member: Person, done_by: Person, at: datetime) -> None:
    """Set away a member who left with no warning, and tell them once.

    The line goes when they were not away already, and never to the person who set themself away.
    """
    was_away = member.id in away_ids(session)
    set_state(session, member, True, done_by, at)
    if not was_away and member.id != done_by.id:
        notify(session, "set_away", member.id, done_by=done_by.id, project_id=project_id, at=at)
