"""The person's stuck work on Home: their own stalls, their agents' stalls, and the deferrals that came back.

The own stalls are read from the person's My tasks, which the caller already has, and one query: the person's newest act
on each of their tickets; the agents' stalls from `stalls.agent_stalls`, the one rule the bell's line reads too; the
deferrals from the projects they own whose return point came.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.infrastructure.catalog import OWNER_ROLE
from app.identity.models import Account, Person
from app.tickets.models import Ticket, TimelineEvent
from app.releases.models import Release
from app.projects.models import Membership, MembershipRole, Project
from app.views.shapes import MyTasks, StuckRow
from app.tickets.stalls import AgentStall


def _own_acts(session: Session, person: Person, slugs: set[str], codes: set[str]) -> dict[tuple[str, str], datetime]:
    """Return {(slug, code): the person's newest act on the ticket}, read from the timeline. One query."""
    if not codes:
        return {}
    rows = session.execute(
        select(Project.slug, Ticket.code, func.max(TimelineEvent.created_at))
        .select_from(TimelineEvent)
        .join(Ticket, and_(Ticket.project_id == TimelineEvent.project_id, Ticket.id == TimelineEvent.ticket_id))
        .join(Project, Project.id == Ticket.project_id)
        .where(TimelineEvent.done_by == person.id, Ticket.code.in_(codes), Project.slug.in_(slugs))
        .group_by(Project.slug, Ticket.code)).all()
    return {(slug, code): at for slug, code, at in rows}


def _deferrals(session: Session, person: Person, zone: str, now: datetime) -> list[StuckRow]:
    """Return the deferrals of the projects the person owns whose return point came, on the person's own day. One query."""
    local = ZoneInfo(zone)
    today = now.astimezone(local).date()
    owned = (select(Membership.project_id).join(MembershipRole, MembershipRole.membership_id == Membership.id)
             .where(Membership.person_id == person.id, Membership.removed_at.is_(None), MembershipRole.role == OWNER_ROLE))
    rows = session.execute(
        select(Project.slug, Ticket.code, Ticket.kind, Ticket.title, Ticket.return_date, Release.name,
               Release.released_at)
        .select_from(Ticket).join(Project, Project.id == Ticket.project_id)
        .outerjoin(Release, and_(Release.project_id == Ticket.project_id, Release.id == Ticket.return_release_id))
        .where(Ticket.project_id.in_(owned), Project.is_active.is_(True), Ticket.status == "deferred",
               or_(Ticket.return_date <= today, Release.status == "released"))).all()
    return [StuckRow(slug=slug, code=code, kind=kind, title=title, why="release", since=released_at, release=release)
            if released_at else
            StuckRow(slug=slug, code=code, kind=kind, title=title, why="date", return_date=return_date,
                     since=datetime.combine(return_date, time.min, tzinfo=local))
            for slug, code, kind, title, return_date, release, released_at in rows]


def stuck(session: Session, person: Person, account: Account, tasks: MyTasks, stalled: list[AgentStall],
          now: datetime) -> list[StuckRow]:
    """Return the person's stuck work, the stalls first and then the deferrals, the oldest first in each.

    `stalled` are the stalls of the agents in the person's queue (`stalls.stalls_in`), read with their tasks.
    """
    rows = [(p.slug, row) for p in tasks.projects for row in [*p.tickets, *p.retests]]
    own = [(slug, row) for slug, row in rows if row.taken_by is None]
    acts = _own_acts(session, person, {slug for slug, _ in own}, {row.code for _, row in own})
    stalls = []
    for slug, row in own:
        moments = [at for at in (row.since, acts.get((slug, row.code))) if at is not None]
        if moments and max(moments) <= now - timedelta(days=account.stall_days):
            stalls.append(StuckRow(slug=slug, code=row.code, kind=row.kind, title=row.title, why="own",
                                   since=max(moments), pause_reason=row.pause_reason if row.row == "ticket" else None))
    stalls += [StuckRow(slug=s.slug, code=s.ticket.code, kind=s.ticket.kind, title=s.ticket.title, why="agent",
                        since=s.since, agent=s.agent.name, pause_reason=s.ticket.pause_reason) for s in stalled]
    return sorted(stalls, key=lambda r: r.since) + sorted(_deferrals(session, person, account.time_zone, now), key=lambda r: r.since)
