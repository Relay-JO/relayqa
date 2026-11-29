"""The admin's engine: the accounts list, an account's memberships, their removal, and the projects overview (ADR 0006).

The admin stands outside every project, so nothing here returns a check's, a ticket's or a ticket's text: an account
carries counts, a membership names and roles, and a project its name, owners, member count and size. The reads span
projects, so the session must be the one that sees every project. Time is passed in (`now`), never read here.
"""
from datetime import datetime

from sqlalchemy import and_, exists, func, select, union_all
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session, aliased

from app.infrastructure.catalog import OWNER_ROLE, ROLE_CODES
from app.infrastructure.db import Base
from app.identity.models import Account, Person
from app.tickets.models import EventAttachment
from app.rounds.models import ResultAttachment
from app.projects.models import Membership, MembershipRole, OwnerGrant, Project
from app.infrastructure.models import Attachment
from app.admin.shapes import (
    AccountMembership, AccountMemberships, AdminAccountOut, OverviewOwner, OwnerCandidate, ProjectOverview,
)
from app.views.shapes import ProjectName
from app.infrastructure.scope import ProjectScoped
from app.projects import memberships, owner_grants
from app.identity import resets
from app.identity.people import display_name
from app.infrastructure.attachments import ABANDONED_AFTER, Abandoned


def accounts(session: Session, now: datetime) -> list[AdminAccountOut]:
    """Return every account, by person id: who it is, whether it is suspended, and what waits on it.

    Four queries however many accounts: the accounts, which hold each one's last sign-in, its active agents (a retired
    one is gone), its memberships and the reset link it asked for.
    """
    rows = session.execute(select(Account, Person).join(Person, Person.id == Account.person_id)
                           .order_by(Person.id)).all()
    agents = dict(session.execute(select(Person.owner_id, func.count())
                                  .where(Person.owner_id.is_not(None), Person.retired_at.is_(None)).group_by(Person.owner_id)).all())
    member_of = dict(session.execute(
        select(Membership.person_id, func.count()).join(Project, Project.id == Membership.project_id)
        .where(Membership.removed_at.is_(None), Project.is_active.is_(True)).group_by(Membership.person_id)).all())
    asked = resets.waiting_since(session, [account.id for account, _ in rows], now)
    return [AdminAccountOut(person_id=person.id, name=person.name, email=account.email, is_admin=person.is_admin,
                            suspended_at=account.suspended_at, agent_count=agents.get(person.id, 0),
                            membership_count=member_of.get(person.id, 0),
                            last_sign_in_at=account.last_sign_in_at, reset_asked_at=asked.get(account.id))
            for account, person in rows]


def memberships_of(session: Session, person: Person, lang: str) -> AccountMemberships:
    """Return the projects the person belongs to with their roles in each, and the person's active agents.

    Each project comes with its other active owners. Names and roles only. Three queries however many projects.
    """
    held = memberships.memberships_held(session, person.id)
    owners = memberships.active_owners_of(session, [project.id for project, _ in held])
    agents = session.scalars(select(Person).where(Person.owner_id == person.id, Person.retired_at.is_(None))
                            .order_by(Person.id))
    return AccountMemberships(
        memberships=[AccountMembership(project_slug=project.slug, project_name=project.name, roles=roles,
                                       other_owners=[owner.name for owner in owners.get(project.id, [])
                                                     if owner.id != person.id])
                     for project, roles in held],
        agents=[display_name(agent, lang) for agent in agents])


def owner_candidates(session: Session, project_id: int, admin_id: int) -> list[OwnerCandidate]:
    """Return the members the admin may name as the project's owner: the humans whose account is active, by person id.

    Never the admin themself. One query however many members.
    """
    rows = session.execute(
        select(Person, Account.email, func.array_agg(MembershipRole.role))
        .join(Membership, Membership.person_id == Person.id)
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .join(Account, Account.person_id == Person.id)
        .where(Membership.project_id == project_id, Membership.removed_at.is_(None), Person.id != admin_id,
               *memberships.ACTIVE_ACCOUNT)
        .group_by(Person.id, Account.email).order_by(Person.id)).all()
    return [OwnerCandidate(person_id=person.id, name=person.name, email=email,
                           roles=[role for role in ROLE_CODES if role in roles]) for person, email, roles in rows]


def _project_tables() -> list:
    """Return the table of every model that belongs to one project: the rows a project's size counts."""
    return [mapper.local_table for mapper in Base.registry.mappers if issubclass(mapper.class_, ProjectScoped)]


def overview(session: Session, now: datetime) -> list[ProjectOverview]:
    """Return every active project as the admin sees it, by name: its owners, member count and size.

    One query however many projects and however many rows they hold: each count is a subquery grouped by project. No
    column of a check, a ticket or a ticket is read.
    """
    every_row = union_all(*(select(table.c.project_id) for table in _project_tables())).subquery()
    rows_of = select(every_row.c.project_id, func.count().label("row_count")).group_by(every_row.c.project_id).subquery()
    files_of = (select(Attachment.project_id, func.sum(Attachment.size_bytes).label("attachment_bytes"))
                .group_by(Attachment.project_id).subquery())
    members_of = (select(Membership.project_id, func.count().label("member_count"))
                  .where(Membership.removed_at.is_(None)).group_by(Membership.project_id).subquery())
    active = and_(*memberships.ACTIVE_ACCOUNT)
    owner = func.json_build_object("name", Person.name, "suspended", ~active)
    owners_of = (
        select(Membership.project_id, func.json_agg(aggregate_order_by(owner, Person.id)).label("owners"),
               func.bool_or(active).label("has_active_owner"))
        .join(MembershipRole, MembershipRole.membership_id == Membership.id)
        .join(Person, Person.id == Membership.person_id).outerjoin(Account, Account.person_id == Person.id)
        .where(Membership.removed_at.is_(None), MembershipRole.role == OWNER_ROLE)
        .group_by(Membership.project_id).subquery())
    named = aliased(Person)
    named_of = (
        select(OwnerGrant.project_id, func.max(named.name).label("named_owner"))
        .join(named, named.id == OwnerGrant.person_id)
        .where(OwnerGrant.by_admin.is_(True), owner_grants.waiting_grant(now))
        .group_by(OwnerGrant.project_id).subquery())
    rows = session.execute(
        select(Project.slug, Project.name, owners_of.c.owners, owners_of.c.has_active_owner,
               members_of.c.member_count, rows_of.c.row_count, files_of.c.attachment_bytes, named_of.c.named_owner)
        .outerjoin(owners_of, owners_of.c.project_id == Project.id)
        .outerjoin(members_of, members_of.c.project_id == Project.id)
        .outerjoin(rows_of, rows_of.c.project_id == Project.id)
        .outerjoin(files_of, files_of.c.project_id == Project.id)
        .outerjoin(named_of, named_of.c.project_id == Project.id)
        .where(Project.is_active.is_(True)).order_by(Project.name, Project.id)).all()
    return [ProjectOverview(slug=slug, name=name, owners=[OverviewOwner(**owner) for owner in owners or []],
                            member_count=member_count or 0, row_count=row_count or 0,
                            attachment_bytes=attachment_bytes or 0, has_active_owner=bool(has_active_owner),
                            named_owner=named_owner)
            for slug, name, owners, has_active_owner, member_count, row_count, attachment_bytes, named_owner in rows]


def project_names(session: Session) -> list[ProjectName]:
    """Return every active project the overview lists, by name, with its slug and name alone: one query."""
    rows = session.execute(select(Project.slug, Project.name).where(Project.is_active.is_(True))
                           .order_by(Project.name, Project.id)).all()
    return [ProjectName(slug=slug, name=name) for slug, name in rows]


def abandoned(session: Session, now: datetime) -> list[Abandoned]:
    """Return the attachments no result and no event links `ABANDONED_AFTER` after their upload, by project and id.

    One query. The session must see every project.
    """
    stmt = (select(Attachment.project_id, Project.slug, Attachment.id, Attachment.stored_name, Attachment.original_name,
                   Attachment.size_bytes, Attachment.created_at)
            .join(Project, Project.id == Attachment.project_id)
            .where(Attachment.created_at < now - ABANDONED_AFTER,
                   ~exists().where(ResultAttachment.attachment_id == Attachment.id),
                   ~exists().where(EventAttachment.attachment_id == Attachment.id))
            .order_by(Project.slug, Attachment.id))
    return [Abandoned(*row) for row in session.execute(stmt)]
