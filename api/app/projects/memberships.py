"""The memberships engine: who belongs to a project, and with which roles.

A role belongs to a membership, never to a person: one person may be an owner in one project and a developer in
another, and hold several roles in one. `roles_in` is the question the other engines ask inside a project; `roles_of`
asks it of a named project, for a command that sees every project.
"""
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import ColumnElement, Select, delete, func, select, update
from sqlalchemy.orm import Session

from app.infrastructure import permissions, security_log
from app.infrastructure.bell import detail, notify
from app.infrastructure.catalog import AGENT_ROLE_CODES, DEVELOPER_ROLE, OWNER_ROLE, ROLE_CODES, TESTER_ROLE
from app.infrastructure.db import utcnow
from app.infrastructure.i18n import text
from app.infrastructure.errors import DomainError
from app.infrastructure.signals import publish
from app.identity.models import Account, Person
from app.projects.models import Membership, MembershipRole, OwnerGrant, Project
from app.projects.team import NO_TEAM, teams
from app.projects.write_lock import hold_write_lock, kept_roles

# What makes a member's account active, on a query that joins Person and, from outside, Account: the person was not
# deactivated and their account is not suspended. The one definition of "an active owner".
ACTIVE_ACCOUNT = (Person.is_active.is_(True), Account.suspended_at.is_(None))

# The roles that hold work in a pool: a developer the fix, a tester the checks, the retests and the questions.
_WORK_ROLES = frozenset({DEVELOPER_ROLE, TESTER_ROLE})

# The command whose permission an assignee must hold, for each work a person can be assigned: a ticket's fix, or a test
# (a ticket's question or retest, and a part of a round).
ASSIGNED_WORK = {"fix": "start_fix", "test": "record_result"}

@dataclass(frozen=True)
class MembershipChanged:
    """Say that people joined or came back to a project, or left it (`change` is "joined" or "left").

    `project_id` is none when the people left every project they were in. Published once by the operation that writes
    the memberships, whatever act reached it.
    """

    project_id: int | None
    person_ids: list[int]
    change: Literal["joined", "left"]


def roles_in(session: Session, person: Person) -> frozenset[str]:
    """Return the roles the person holds in the project the session is scoped to; none for a person outside it.

    The answer is kept on the session (`write_lock.kept_roles`), which lives for one request, so an engine that asks
    once per ticket costs one query. `add_member` forgets it for the person it changes, and the project's write lock
    forgets it at each wait, so a writer checks the roles committed while it waited.
    """
    known = kept_roles(session)
    if person.id not in known:
        known[person.id] = frozenset(session.scalars(
            select(MembershipRole.role).join(Membership, Membership.id == MembershipRole.membership_id)
            .where(Membership.person_id == person.id, Membership.removed_at.is_(None))))
    return known[person.id]


def add_member(session: Session, project_id: int, person_id: int, roles: Iterable[str],
               at: datetime | None = None) -> Membership:
    """Make a person a member of a project with these roles, or add the roles to the membership they have.

    The project is named, not taken from the session's scope, because the session that creates a project sees every
    project.

    Raises:
        ValueError: for a role that is not one of the catalog's, which is a bug and never a person's mistake.
    """
    wanted = list(dict.fromkeys(roles))
    unknown = [role for role in wanted if role not in ROLE_CODES]
    if unknown:
        raise ValueError(f"unknown roles: {unknown}")
    hold_write_lock(session, [project_id])
    membership = session.scalar(select(Membership).where(Membership.project_id == project_id,
                                                         Membership.person_id == person_id))
    if membership is None:
        membership = Membership(project_id=project_id, person_id=person_id, created_at=at or utcnow())
        session.add(membership)
        session.flush()
    membership.removed_at = None
    held = set(session.scalars(select(MembershipRole.role).where(MembershipRole.project_id == project_id,
                                                                 MembershipRole.membership_id == membership.id)))
    session.add_all(MembershipRole(project_id=project_id, membership_id=membership.id, role=role)
                    for role in wanted if role not in held)
    session.flush()
    kept_roles(session).pop(person_id, None)
    publish(session, MembershipChanged(project_id, [person_id], "joined"))
    return membership


def members(session: Session) -> list[tuple[Person, list[str], datetime | None]]:
    """Return the members of the session's project, by person id, with each one's roles in the catalog's order.

    The third value is since when the member is away; null while they are available. One query however many members.
    """
    rows = session.execute(
        select(Person, MembershipRole.role, Membership.away_since).join(Membership, Membership.person_id == Person.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .where(Membership.removed_at.is_(None), Person.is_active.is_(True)).order_by(Person.id)).all()
    held: dict[int, tuple[Person, set[str], datetime | None]] = {}
    for person, role, away_since in rows:
        held.setdefault(person.id, (person, set(), away_since))[1].add(role)
    return [(person, [role for role in ROLE_CODES if role in roles], away_since)
            for person, roles, away_since in held.values()]


def assignable_to(person: Person, roles: Iterable[str]) -> list[str]:
    """Return the works the person can be assigned, from the keys of `ASSIGNED_WORK`: those whose command they may run.

    An agent is assigned none: its work is its owner's, so the owner is the one to assign.
    """
    if person.kind == "agent":
        return []
    held = frozenset(roles)
    return [work for work, command in ASSIGNED_WORK.items() if permissions.may(person, held, command)]


def suspended_ids(session: Session) -> set[int]:
    """Return the ids of the session's project's members whose account is suspended. One query."""
    return set(session.scalars(
        select(Account.person_id).join(Membership, Membership.person_id == Account.person_id)
        .where(Membership.removed_at.is_(None), Account.suspended_at.is_not(None))))


def member_actions(caller: Person, roles: frozenset[str], member: Person, held: Collection[str], away: bool,
                   owners: int) -> list[str]:
    """Return what the caller may do about this member now, in the order of `MEMBER_ACTIONS`: the table's rows, and the refusals the commands make.

    `held` are the member's roles and `owners` how many members hold the owner role. Another owner is out of the
    caller's reach (`_require_out_of_reach_of_others`), and the last owner does not leave (`require_another_owner`; `owners`
    counts the active ones). An agent is removed by its owner through `remove_my_agent`. Setting a member away is the
    page's narrower choice: the server also takes another owner, oneself or an agent, and the relation of a pool's owner
    (`their_pool_owner`) takes a query a member, so the page offers it by the caller's roles alone for an available human.
    """
    yours = member.id == caller.id
    in_reach = yours or OWNER_ROLE not in held
    fits = {
        "change_roles": in_reach,
        "remove_member": in_reach and not yours,
        "remove_my_agent": member.kind == "agent" and member.owner_id == caller.id,
        "set_member_away": in_reach and not yours and not away and member.kind == "human",
        "leave_project": yours and not (OWNER_ROLE in held and owners == 1),
    }
    return [command for command in permissions.MEMBER_ACTIONS if fits[command] and permissions.may(caller, roles, command)]


def member_project_ids(person_id: int | ColumnElement) -> Select:
    """Return the ids of the projects the person is a member of now, as a subquery for the caller's statement.

    `person_id` is one person's id, or a column of the caller's statement over many people. No query of its own.
    """
    return select(Membership.project_id).where(Membership.person_id == person_id, Membership.removed_at.is_(None))


def clean_roles(roles: Iterable[str], *, allow_owner: bool = False) -> list[str]:
    """Return the roles a person named, without duplicates and in the catalog's order.

    The owner role is allowed only where it is already held (`allow_owner`): it is otherwise given by an owner grant.

    Raises:
        DomainError: ROLES_REQUIRED, ROLE_UNKNOWN, OWNER_ROLE_BY_GRANT.
    """
    named = list(dict.fromkeys(roles))
    if not named:
        raise DomainError("ROLES_REQUIRED")
    for role in named:
        if role not in ROLE_CODES:
            raise DomainError("ROLE_UNKNOWN", role=role)
    if OWNER_ROLE in named and not allow_owner:
        raise DomainError("OWNER_ROLE_BY_GRANT")
    return [role for role in ROLE_CODES if role in named]


def _active(project_id: int, person_id: int | list[int]):
    """Return the condition that names the membership of a person, or of each person in a list, in the project, while it lasts."""
    who = Membership.person_id.in_(person_id) if isinstance(person_id, list) else Membership.person_id == person_id
    return (Membership.project_id == project_id, who, Membership.removed_at.is_(None))


def roles_of(session: Session, project_id: int, person_id: int) -> frozenset[str]:
    """Return the roles the person holds in the project, none for a person who is no member.

    Unlike `roles_in` it names the project, so it serves a command that sees every project, and it reads the
    database each time.
    """
    return frozenset(session.scalars(
        select(MembershipRole.role).join(Membership, Membership.id == MembershipRole.membership_id)
        .where(MembershipRole.project_id == project_id, *_active(project_id, person_id))))


def member_person(session: Session, project_id: int, person_id: int) -> Person:
    """Return the person, who must be a member of the project.

    Raises:
        DomainError: MEMBER_NOT_FOUND for a person who holds no membership in the project.
    """
    return member_people(session, project_id, [person_id])[0]


def member_people(session: Session, project_id: int, person_ids: list[int]) -> list[Person]:
    """Return the people with these ids, each once, in the order given, who must all be members of the project. One query, none for none.

    Raises:
        DomainError: MEMBER_NOT_FOUND for the first person who holds no membership in the project.
    """
    if not person_ids:
        return []
    wanted = list(dict.fromkeys(person_ids))
    found = {person.id: person for person in session.scalars(
        select(Person).join(Membership, Membership.person_id == Person.id).where(*_active(project_id, wanted)))}
    missing = next((person_id for person_id in wanted if person_id not in found), None)
    if missing is not None:
        raise DomainError("MEMBER_NOT_FOUND", person_id=missing)
    return [found[person_id] for person_id in wanted]


def set_roles(session: Session, project_id: int, person_id: int, roles: Iterable[str], at: datetime) -> None:
    """Make these the whole set of roles the person holds in the project; no role at all ends the membership.

    The roles' rows are replaced, so a person who is added again later starts with the roles they are given then and not
    the ones they held before.
    """
    hold_write_lock(session, [project_id])
    wanted = set(roles)
    membership = session.scalar(select(Membership).where(*_active(project_id, person_id)))
    if membership is None:
        return
    held = set(session.scalars(select(MembershipRole.role).where(MembershipRole.membership_id == membership.id)))
    if OWNER_ROLE in held - wanted:
        _end_grants_of(session, project_id, person_id, at)
    if held - wanted:
        session.execute(delete(MembershipRole).where(MembershipRole.membership_id == membership.id,
                                                     MembershipRole.role.in_(held - wanted)))
    session.add_all(MembershipRole(project_id=project_id, membership_id=membership.id, role=role)
                    for role in ROLE_CODES if role in wanted - held)
    if not wanted:
        membership.removed_at = at
    session.flush()
    kept_roles(session).pop(person_id, None)
    if not wanted:
        publish(session, MembershipChanged(project_id, [person_id], "left"))


def _end_grants_of(session: Session, project_id: int, person_id: int, at: datetime) -> None:
    """Cancel the owner grants this person offered and nobody answered: a grant ends when its granter stops being an owner.

    The admin's naming of an owner (`by_admin`) has no granter in the project, and keeps waiting.
    """
    session.execute(update(OwnerGrant).where(
        OwnerGrant.project_id == project_id, OwnerGrant.granted_by == person_id, OwnerGrant.by_admin.is_(False),
        OwnerGrant.accepted_at.is_(None), OwnerGrant.declined_at.is_(None), OwnerGrant.cancelled_at.is_(None))
        .values(cancelled_at=at))


def agents_in(session: Session, project_id: int, owner_id: int) -> list[Person]:
    """Return the agents of this human that are members of the project."""
    return list(session.scalars(
        select(Person).join(Membership, Membership.person_id == Person.id)
        .where(Person.owner_id == owner_id, Membership.project_id == project_id, Membership.removed_at.is_(None))
        .order_by(Person.id)))


def set_member_roles(session: Session, project_id: int, person: Person, roles: Iterable[str], at: datetime) -> None:
    """Set a member's roles, and hold the roles of their agents under them in the same transaction.

    An agent never holds a role its owner does not: it loses what the human lost, and leaves when nothing is left.
    """
    wanted = set(roles)
    set_roles(session, project_id, person.id, wanted, at)
    for agent in agents_in(session, project_id, person.id):
        set_roles(session, project_id, agent.id, roles_of(session, project_id, agent.id) & wanted, at)


def require_agent_roles(session: Session, project_id: int, agent: Person, roles: Iterable[str]) -> None:
    """Check that the roles may be an agent's: never the owner role, and none that its owner lacks in the project.

    Raises:
        DomainError: AGENT_CANNOT_BE_OWNER, AGENT_ROLE_ABOVE_OWNER.
    """
    named = set(roles)
    if OWNER_ROLE in named:
        raise DomainError("AGENT_CANNOT_BE_OWNER")
    held = roles_of(session, project_id, agent.owner_id)  # read once: a condition of the comprehension runs a role at a time
    above = [role for role in AGENT_ROLE_CODES if role in named - held]
    if above:
        raise DomainError("AGENT_ROLE_ABOVE_OWNER", roles=above)


def lock_owners(session: Session, project_id: int) -> set[int]:
    """Return the ids of the project's active owners, with their role rows locked until the transaction ends.

    Every act that could leave the project without an owner reads them here first: two such acts at the same moment
    follow each other, and the second sees what the first left. An owner whose account is suspended is not
    active.
    """
    # A queue return holds the project lock before these rows; owner grants use the same order.
    hold_write_lock(session, [project_id])
    rows = session.execute(
        select(Membership.person_id).join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .join(Person, Person.id == Membership.person_id).outerjoin(Account, Account.person_id == Person.id)
        .where(Membership.project_id == project_id, Membership.removed_at.is_(None),
               MembershipRole.role == OWNER_ROLE, *ACTIVE_ACCOUNT)
        .with_for_update(of=MembershipRole)).all()
    return {person_id for (person_id,) in rows}


def active_owners_of(session: Session, project_ids: Iterable[int]) -> dict[int, list[Person]]:
    """Return the active owners of each of these projects, by project id. One query however many projects.

    The session must see every project.
    """
    rows = session.execute(
        select(Membership.project_id, Person).join(Person, Person.id == Membership.person_id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .outerjoin(Account, Account.person_id == Person.id)
        .where(Membership.project_id.in_(list(project_ids)), Membership.removed_at.is_(None),
               MembershipRole.role == OWNER_ROLE, *ACTIVE_ACCOUNT).order_by(Person.id)).all()
    owners: dict[int, list[Person]] = {}
    for project_id, person in rows:
        owners.setdefault(project_id, []).append(person)
    return owners


def memberships_held(session: Session, person_id: int) -> list[tuple[Project, list[str]]]:
    """Return the active projects the person is a member of, with their roles in each in the catalog's order.

    One query however many projects, ordered by the project's name. The session must see every project.
    """
    rows = session.execute(
        select(Project, func.array_agg(MembershipRole.role)).join(Membership, Membership.project_id == Project.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .where(Membership.person_id == person_id, Membership.removed_at.is_(None), Project.is_active.is_(True))
        .group_by(Project.id).order_by(Project.name, Project.id)).all()
    return [(project, [role for role in ROLE_CODES if role in roles]) for project, roles in rows]


def require_another_owner(session: Session, project_id: int, person_id: int) -> None:
    """Check that the project keeps an owner when this person stops being one; return at once for a person who is none.

    Raises:
        DomainError: LAST_OWNER.
    """
    owners = lock_owners(session, project_id)
    if person_id in owners and not owners - {person_id}:
        raise DomainError("LAST_OWNER")


def end_all_memberships(session: Session, person: Person, at: datetime) -> list[tuple[Project, list[str]]]:
    """End every membership of the person and their agents and return the person's projects and roles before removal.

    Hold the all-project gate before discovering memberships, including the snapshot used for security events and
    notifications. Admissions wait until this transaction ends. The statement count is independent of project count,
    besides the move of what the person and their agents held. Waiting owner grants they offered end with them.
    No last-owner check applies to the admin's removal of a suspended account. The session sees every project.
    """
    hold_write_lock(session, all_projects=True)
    held = memberships_held(session, person.id)
    leaving = select(Person.id).where((Person.id == person.id) | (Person.owner_id == person.id))
    ended = select(Membership.id).where(Membership.person_id.in_(leaving), Membership.removed_at.is_(None))
    session.execute(update(OwnerGrant).where(
        OwnerGrant.granted_by == person.id, OwnerGrant.by_admin.is_(False), OwnerGrant.accepted_at.is_(None),
        OwnerGrant.declined_at.is_(None), OwnerGrant.cancelled_at.is_(None))
        .values(cancelled_at=at).execution_options(synchronize_session=False))
    session.execute(delete(MembershipRole).where(MembershipRole.membership_id.in_(ended))
                    .execution_options(synchronize_session=False))
    session.execute(update(Membership).where(Membership.person_id.in_(leaving), Membership.removed_at.is_(None))
                    .values(removed_at=at).execution_options(synchronize_session=False))
    kept_roles(session).clear()
    publish(session, MembershipChanged(None, list(session.scalars(leaving).all()), "left"))
    return held


def _require_out_of_reach_of_others(held: frozenset[str], member: Person, caller: Person) -> None:
    """Check that the member is not another owner than the caller.

    Raises:
        DomainError: OWNER_CHANGES_OWN_ROLES.
    """
    if OWNER_ROLE in held and member.id != caller.id:
        raise DomainError("OWNER_CHANGES_OWN_ROLES")


@dataclass(frozen=True)
class RoleChange:
    """A role change the project accepts: the member, the roles they hold now, and the roles they are to hold."""

    member: Person
    before: frozenset[str]
    after: list[str]


def check_role_change(session: Session, project_id: int, caller: Person, member_id: int,
                      roles: Iterable[str]) -> RoleChange:
    """Check that the caller may set these roles on the member, and return the change.

    Takes the project's write lock first: what the change gives back and the owners it reads share it. Another owner is
    out of the caller's reach: an owner's roles are that owner's alone to change, and the owner role is never set here,
    only kept. An agent's roles stay within its owner's, and a project keeps an owner.
    """
    hold_write_lock(session, [project_id])
    member = member_person(session, project_id, member_id)
    before = roles_of(session, project_id, member.id)
    _require_out_of_reach_of_others(before, member, caller)
    # an agent is told apart first: the owner role is never its own, whatever way it is asked for
    after = clean_roles(roles, allow_owner=OWNER_ROLE in before or member.kind == "agent")
    if member.kind == "agent":
        require_agent_roles(session, project_id, member, after)
    if OWNER_ROLE in before and OWNER_ROLE not in after:
        require_another_owner(session, project_id, member.id)
    return RoleChange(member, before, after)


def member_to_remove(session: Session, project_id: int, caller: Person, member_id: int) -> Person:
    """Return the member the caller may remove, with the project's write lock held: another owner is out of reach."""
    hold_write_lock(session, [project_id])
    member = member_person(session, project_id, member_id)
    _require_out_of_reach_of_others(roles_of(session, project_id, member.id), member, caller)
    return member


def roles_that_hold_work(roles: Iterable[str]) -> frozenset[str]:
    """Return which of these roles hold work in a pool: the developer's and the tester's."""
    return frozenset(roles) & _WORK_ROLES


def _role_text(roles: Iterable[str]) -> str:
    """Return the roles as the log and the bell tell them: role codes in the catalog's order, joined by commas."""
    held = frozenset(roles)
    return ",".join(role for role in ROLE_CODES if role in held)


def write_role_change(session: Session, project_id: int, change: RoleChange, done_by: Person, ip: str | None,
                      at: datetime) -> None:
    """Write the roles a role change sets, log it, and tell the member, never the person who changed their own roles."""
    set_member_roles(session, project_id, change.member, change.after, at)
    security_log.record(session, "roles_changed", done_by=done_by.id, subject_id=change.member.id,
                        project_id=project_id, ip=ip, detail=f"{_role_text(change.before)} -> {_role_text(change.after)}",
                        at=at)
    if change.member.id != done_by.id:
        notify(session, "roles_changed", change.member.id, done_by=done_by.id, project_id=project_id,
               detail=_role_text(change.after), at=at)


def give_back_reason(left: bool, lang: str) -> str:
    """Return the reason a give back records, in the language of whoever acted: the member left, or lost the role."""
    return text("MEMBER_LEFT" if left else "MEMBER_LOST_ROLE", lang)


def write_removal(session: Session, project_id: int, member: Person, done_by: Person, ip: str | None,
                  at: datetime) -> None:
    """End a removed member's roles, with their agents', and log the removal."""
    set_member_roles(session, project_id, member, [], at)
    security_log.record(session, "member_removed", done_by=done_by.id, subject_id=member.id, project_id=project_id,
                        ip=ip, at=at)


def write_leaving(session: Session, project_id: int, person: Person, ip: str | None, at: datetime) -> None:
    """End the roles of a person who leaves by themself, with their agents', and log that they left."""
    set_member_roles(session, project_id, person, [], at)
    security_log.record(session, "member_left", done_by=person.id, project_id=project_id, ip=ip, at=at)


def work_returned(session: Session, project_id: int, member: Person, left: bool, pool_owner_ids: Iterable[int],
                  checks: int, tickets: int, at: datetime) -> None:
    """Tell the pools' owners and the owners that a member's work came back to the pools, because they left or lost a role.

    Nothing is told when nothing came back. `pool_owner_ids` are the owners of the pools the work came to; each person
    told is a member, told once and never the member whose work came back, who is the line's `done_by`. The
    line carries its facts as JSON in `detail`, and the UI words it.
    """
    if not checks and not tickets:
        return
    team = teams(session, [project_id]).get(project_id, NO_TEAM)
    for person_id in sorted(((set(pool_owner_ids) | team.owners) & team.members) - {member.id}):
        notify(session, "work_returned", person_id, done_by=member.id, project_id=project_id, at=at,
               detail=detail(why="left" if left else "lost_role", checks=checks, tickets=tickets))
