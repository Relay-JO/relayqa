"""The agents' stalls: an open ticket an agent took and left a day, and the scan that tells each owner once per silence."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.infrastructure.catalog import AGENT_STALL_DAYS, REOPEN_EVENTS
from app.infrastructure.models import Notification
from app.identity.models import Person
from app.tickets.models import Ticket
from app.projects.models import Project
from app.infrastructure import bell
from app.tickets import ball
from app.infrastructure.bell import notify
from app.tickets.timeline import events_of


@dataclass(frozen=True)
class AgentStall:
    """An open ticket an active agent took and has left a day: the agent, the ticket, its project, when the silence began."""
    agent: Person
    ticket: Ticket
    slug: str
    since: datetime


def agent_stalls(session: Session, now: datetime, *, owner_id: int | None = None) -> list[AgentStall]:
    """Return every open ticket an active agent took and has left a day, across the projects or in one owner's queue.

    Four queries however many tickets: the fixes held, their events, the agents and their acts.
    """
    found = fixes_held(session, owner_id)
    last, stamps = events_of(session, [t.id for t, _ in found])
    return stalls_in(found, stamps, ball.agents_at_work(session, {t.id: (t.status, last.get(t.id, {})) for t, _ in found}),
                     now)


def fixes_held(session: Session, owner_id: int | None) -> list[tuple[Ticket, str]]:
    """Return the open tickets in their fix's statuses that someone holds, or that this owner holds, with their slug.

    In the active projects. One query.
    """
    queue = Ticket.assignee_id.is_not(None) if owner_id is None else Ticket.assignee_id == owner_id
    return list(session.execute(select(Ticket, Project.slug).join(Project, Project.id == Ticket.project_id)
                                .where(Ticket.status.in_(ball.FIX_STATUSES), queue, Project.is_active.is_(True))).all())


def stalls_in(found: list[tuple[Ticket, str]], stamps: dict[int, dict], at_work: dict[int, ball.AtWork],
              now: datetime) -> list[AgentStall]:
    """Return the stalls among the fixes held (`fixes_held`), from their events' moments and the agents at work on them.

    The silence begins at the agent's newest act on the ticket, or when the ticket came back to it reopened, whichever is
    later: a ticket reopened a minute ago was not left. No query: the caller read `stamps` (`timeline.events_of`) and
    `at_work` (`ball.agents_at_work`).
    """
    stalls = []
    for ticket, slug in found:
        work = at_work.get(ticket.id)
        if work is None:
            continue
        came = stamps.get(ticket.id, {})
        since = max([work.acted_at, *(came[kind] for kind in REOPEN_EVENTS if kind in came)])
        if since <= now - timedelta(days=AGENT_STALL_DAYS):
            stalls.append(AgentStall(work.agent, ticket, slug, since))
    return stalls


def tell_agent_stalls(session: Session, now: datetime) -> int:
    """Write one `agent_stalled` line to the owner of each stalled agent that has none for this silence; return how many."""
    session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": STALL_SCAN_LOCK})
    stalls = agent_stalls(session, now)
    if not stalls:
        return 0
    details = [bell.detail(code=s.ticket.code, since=s.since.isoformat()) for s in stalls]
    # the lines already written for these silences, matched on their facts: a stall of a month is still told once
    told = set(session.execute(
        select(Notification.person_id, Notification.done_by, Notification.project_id, Notification.detail)
        .where(Notification.kind == "agent_stalled", Notification.person_id.in_({s.agent.owner_id for s in stalls}),
               Notification.detail.in_(details))).all())
    written = 0
    for stall, detail in zip(stalls, details):
        agent, project_id = stall.agent, stall.ticket.project_id
        if (agent.owner_id, agent.id, project_id, detail) in told:
            continue
        notify(session, "agent_stalled", agent.owner_id, done_by=agent.id, project_id=project_id, detail=detail, at=now)
        written += 1
    return written


# The stall scan's advisory lock: a second process's scan waits for the first's commit, then reads its
# lines, so a silence is told once however many processes scan.
STALL_SCAN_LOCK = 72510004
