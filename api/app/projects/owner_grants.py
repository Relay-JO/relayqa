"""The owner grants engine: the owner role offered to a member, who becomes an owner on accepting.

A grant waits 3 days for its answer: the member accepts or declines, the granter cancels, and one not answered lapses.
It may carry a transfer: at the acceptance the granter's owner role drops, in the same transaction. A grant also ends
when its granter stops being an owner of the project, and is never offered to an agent. Time is passed in (`now`),
never read here, so a test moves it without waiting.
"""
from datetime import datetime, timedelta

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import OWNER_ROLE
from app.infrastructure.errors import DomainError
from app.projects.models import OwnerGrant, Project
from app.identity.models import Person
from app.projects.shapes import OwnerGrantOut
from app.projects import memberships
from app.identity.people import display_name
from app.projects.write_lock import hold_write_lock

# An owner grant not answered lapses after this many days.
OWNER_GRANT_DAYS = 3
OWNER_GRANT_LIFETIME = timedelta(days=OWNER_GRANT_DAYS)


def waiting_grant(now: datetime):
    """Return the condition "this owner grant still waits": not answered, not cancelled, not lapsed, at `now`.

    For a query; `_waits` is the same rule on a grant already loaded.
    """
    return and_(OwnerGrant.accepted_at.is_(None), OwnerGrant.declined_at.is_(None), OwnerGrant.cancelled_at.is_(None),
                OwnerGrant.expires_at > now)


def _waits(grant: OwnerGrant, now: datetime) -> bool:
    """Return whether the grant still waits: not answered, not cancelled, not lapsed (`waiting_grant`'s rule, on a loaded grant)."""
    return (grant.accepted_at is None and grant.declined_at is None and grant.cancelled_at is None
            and grant.expires_at > now)


def offer(session: Session, project_id: int, granter: Person, member_id: int, drop_mine: bool,
          now: datetime) -> OwnerGrant:
    """Offer a member of the project the owner role, in the session's project.

    The project's owners are held, so two offers at the same moment follow each other and one grant waits for a person.

    Raises:
        DomainError: AGENT_CANNOT_BE_OWNER, MEMBER_ALREADY_OWNER, OWNER_GRANT_PENDING.
    """
    member = memberships.member_person(session, project_id, member_id)
    if member.kind == "agent":
        raise DomainError("AGENT_CANNOT_BE_OWNER")
    memberships.lock_owners(session, project_id)
    if OWNER_ROLE in memberships.roles_of(session, project_id, member.id):
        raise DomainError("MEMBER_ALREADY_OWNER")
    held = session.scalars(select(OwnerGrant).where(OwnerGrant.person_id == member.id))
    if any(_waits(grant, now) for grant in held):
        raise DomainError("OWNER_GRANT_PENDING")
    grant = OwnerGrant(person_id=member.id, granted_by=granter.id, drop_mine=drop_mine, by_admin=False,
                       created_at=now, expires_at=now + OWNER_GRANT_LIFETIME)
    session.add(grant)
    session.flush()
    return grant


def name_owner(session: Session, project_id: int, admin: Person, person: Person, now: datetime) -> OwnerGrant:
    """Offer the owner role of a project with no active owner to the person the admin names.

    The person may be a member or come from outside the project: they become a member and an owner on accepting. A
    naming that still waits for the project is cancelled, so the admin names again. The session must see every project.

    Raises:
        DomainError: PROJECT_HAS_ACTIVE_OWNER, ADMIN_CANNOT_NAME_SELF, AGENT_CANNOT_BE_OWNER.
    """
    hold_write_lock(session, [project_id])
    # a project with no active owner has no owner row to hold: its own row is held instead
    session.get(Project, project_id, with_for_update=True)
    if memberships.lock_owners(session, project_id):
        raise DomainError("PROJECT_HAS_ACTIVE_OWNER")
    if person.id == admin.id:
        raise DomainError("ADMIN_CANNOT_NAME_SELF")
    if person.kind == "agent":
        raise DomainError("AGENT_CANNOT_BE_OWNER")
    session.execute(update(OwnerGrant).where(
        OwnerGrant.project_id == project_id, OwnerGrant.by_admin.is_(True), OwnerGrant.accepted_at.is_(None),
        OwnerGrant.declined_at.is_(None), OwnerGrant.cancelled_at.is_(None)).values(cancelled_at=now))
    grant = OwnerGrant(project_id=project_id, person_id=person.id, granted_by=admin.id, drop_mine=False, by_admin=True,
                       created_at=now, expires_at=now + OWNER_GRANT_LIFETIME)
    session.add(grant)
    session.flush()
    return grant


def waiting(session: Session, lang: str, now: datetime) -> list[OwnerGrantOut]:
    """Return the session's project's grants that wait for an answer, oldest first. One query however many."""
    member, granter = aliased(Person), aliased(Person)
    rows = session.execute(
        select(OwnerGrant, member, granter).join(member, member.id == OwnerGrant.person_id)
        .join(granter, granter.id == OwnerGrant.granted_by)
        .where(waiting_grant(now)).order_by(OwnerGrant.id)).all()
    return [OwnerGrantOut(id=g.id, person_id=g.person_id, person_name=display_name(who, lang),
                          granted_by_id=g.granted_by, granted_by_name=display_name(by, lang), drop_mine=g.drop_mine, created_at=g.created_at,
                          expires_at=g.expires_at)
            for g, who, by in rows]


def as_out(session: Session, grant: OwnerGrant, lang: str) -> OwnerGrantOut:
    """Return one grant as the project's members see it."""
    return OwnerGrantOut(id=grant.id, person_id=grant.person_id,
                         person_name=display_name(session.get(Person, grant.person_id), lang),
                         granted_by_id=grant.granted_by, granted_by_name=display_name(session.get(Person, grant.granted_by), lang),
                         drop_mine=grant.drop_mine, created_at=grant.created_at, expires_at=grant.expires_at)


def _held_grant(session: Session, grant_id: int) -> OwnerGrant | None:
    """Lock and refresh a grant after its project, so cancelling it during a queue return cannot invert the locks."""
    project_id = session.scalar(select(OwnerGrant.project_id).where(OwnerGrant.id == grant_id))
    if project_id is None:
        return None
    hold_write_lock(session, [project_id])
    return session.scalar(select(OwnerGrant).where(OwnerGrant.id == grant_id).with_for_update()
                          .execution_options(populate_existing=True))


def for_member(session: Session, grant_id: int, person_id: int, now: datetime) -> OwnerGrant:
    """Return the grant offered to this person, held for this transaction, which must still be answerable.

    A grant ends when it was answered, cancelled or lapsed, and when its granter is no longer an owner of the project
    (the admin's naming has no granter in the project, and keeps waiting). One answer for all of them, and for a grant
    that is not theirs.

    Raises:
        DomainError: OWNER_GRANT_INVALID.
    """
    grant = _held_grant(session, grant_id)
    if grant is None or grant.person_id != person_id or not _waits(grant, now):
        raise DomainError("OWNER_GRANT_INVALID")
    if not grant.by_admin and OWNER_ROLE not in memberships.roles_of(session, grant.project_id, grant.granted_by):
        raise DomainError("OWNER_GRANT_INVALID")
    return grant


def accept(session: Session, grant: OwnerGrant, now: datetime) -> None:
    """Make the member an owner, and take the granter's owner role when the grant is a transfer.

    The project's owners are held first, and the granter keeps their other roles; a granter left with no role leaves the
    project, and their agents with them. The admin's naming stands only while the project has no active owner: once an
    owner is back, the admin changes nothing there.

    Raises:
        DomainError: OWNER_GRANT_INVALID for a grant to a person who is no longer a member of the project, and for the
            admin's naming of an owner for a project that has an active owner again.
    """
    owners = memberships.lock_owners(session, grant.project_id)
    if grant.by_admin and owners:
        raise DomainError("OWNER_GRANT_INVALID")
    held = memberships.roles_of(session, grant.project_id, grant.person_id)
    if not held and not grant.by_admin:
        raise DomainError("OWNER_GRANT_INVALID")
    if held:
        memberships.set_member_roles(session, grant.project_id, session.get(Person, grant.person_id),
                                     held | {OWNER_ROLE}, now)
    else:
        memberships.add_member(session, grant.project_id, grant.person_id, [OWNER_ROLE], now)
    if grant.drop_mine:
        kept = memberships.roles_of(session, grant.project_id, grant.granted_by) - {OWNER_ROLE}
        memberships.set_member_roles(session, grant.project_id, session.get(Person, grant.granted_by), kept, now)
    grant.accepted_at = now


def cancel(session: Session, grant_id: int, granter: Person, now: datetime) -> OwnerGrant:
    """Cancel a grant before it is answered; only its granter may.

    Raises:
        DomainError: OWNER_GRANT_NOT_FOUND, OWNER_GRANT_INVALID for one answered, cancelled or lapsed, or one that is
            another owner's.
    """
    grant = _held_grant(session, grant_id)
    if grant is None:
        raise DomainError("OWNER_GRANT_NOT_FOUND", grant_id=grant_id)
    if grant.granted_by != granter.id or not _waits(grant, now):
        raise DomainError("OWNER_GRANT_INVALID")
    grant.cancelled_at = now
    return grant
