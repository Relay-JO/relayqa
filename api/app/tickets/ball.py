"""Work out which pool a ticket waits in, who holds it, and whose turn it is."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure import permissions
from app.infrastructure.catalog import OPEN_STATUSES
from app.tickets.models import Ticket, TimelineEvent
from app.tickets.timeline import tickets_last_acts
from app.identity.models import Person
from app.projects.team import NO_BALL, Ball, Team, team_of
from app.projects.work import worker_id


def ticket_pool_owner():
    """Return the SQL value "the id of this ticket's pool's owner": its opener, or the opener's owner for an agent."""
    opener = aliased(Person)
    return (select(func.coalesce(opener.owner_id, opener.id)).where(opener.id == Ticket.created_by)
            .correlate_except(opener).scalar_subquery())


def open_tickets_held(session: Session, person: Person, column) -> list[tuple[Ticket, int]]:
    """Return the open tickets the person holds by `column` (a ticket's assignee column), each with its pool's owner id.

    In ticket order, one query.
    """
    return session.execute(select(Ticket, ticket_pool_owner())
                           .where(Ticket.status.in_(OPEN_STATUSES), column == person.id).order_by(Ticket.id)).all()


def pool_has_ticket_held_by(session: Session, person: Person, member: Person) -> bool:
    """Return whether an open ticket in the pool of the person is the member's to fix. One query."""
    return session.scalar(select(Ticket.id).where(Ticket.status.in_(OPEN_STATUSES), Ticket.assignee_id == member.id,
                                                  ticket_pool_owner() == person.id).limit(1)) is not None


def ticket_relations(session: Session, ticket: Ticket, person: Person) -> frozenset[str]:
    """Return the person's relations to a ticket: the owner of its pool, or none."""
    owner_id = worker_id(session.get(Person, ticket.created_by))
    return frozenset({permissions.TICKET_POOL_OWNER}) if owner_id == person.id else frozenset()


# The statuses a ticket's fix is worked in; in the other open ones it waits for an answer: a question or a retest.
FIX_STATUSES = ("new", "in_progress", "reopened")

# The events that put a ticket's fix in its holder's queue: the newest says who took it.
TAKING_EVENTS = ("assigned", "taken", "start_fix")


def fix_taker(status: str, newest: dict[str, tuple]) -> int | None:
    """Return who did the newest act that put a ticket's fix in its holder's queue: an assignment, a take or a start.

    `newest` holds the ticket's newest event of each type, as {type: (`done_by`, …, event id)}. None for a ticket that
    has none, or whose fix's statuses are behind it. A reopened ticket names who took it before: the card says that
    agent worked on it.
    """
    acts = [newest[kind] for kind in TAKING_EVENTS if kind in newest]
    if status not in FIX_STATUSES or not acts:
        return None
    return max(acts, key=lambda act: act[-1])[0]


@dataclass(frozen=True)
class AtWork:
    """An active agent at work on a ticket's fix, and its newest act on the ticket."""
    agent: Person
    acted_at: datetime


def _works(person: Person | None) -> bool:
    """Return whether this person is an agent that works: one that is retired works on nothing."""
    return person is not None and person.kind == "agent" and person.retired_at is None


def agent_at_work(ticket: Ticket, events: list[TimelineEvent], people: dict[int, Person]) -> AtWork | None:
    """Return the active agent that took the ticket's fix, with its newest act on it, from the ticket's loaded events; else None.

    The taker is `fix_taker`'s; the taker did the taking event, so it has an act on the ticket. The ticket's
    own page reads it; `agents_at_work` is the same rule for many tickets.
    """
    taker = fix_taker(ticket.status, {e.event_type: (e.done_by, e.id) for e in events})
    if taker is None or not _works(people[taker]):
        return None
    return AtWork(people[taker], max(e.created_at for e in events if e.done_by == taker))


def agents_at_work(session: Session, fixes: dict[int, tuple[str, dict]]) -> dict[int, AtWork]:
    """Return {ticket id: the active agent that took its fix, and its newest act on it}, for the tickets given.

    `fixes` is {ticket id: (its status, its newest events by type, as `timeline.events_of` gives them)}. A ticket with no
    agent at work is not a key. Two queries however many tickets, none for none; the rule of `agent_at_work`.
    """
    takers = {ticket_id: fix_taker(status, newest) for ticket_id, (status, newest) in fixes.items()}
    ids = set(takers.values()) - {None}
    agents = {p.id: p for p in session.scalars(select(Person).where(Person.id.in_(ids))) if _works(p)} if ids else {}
    acts = tickets_last_acts(session, {(ticket_id, taker) for ticket_id, taker in takers.items() if taker in agents})
    return {ticket_id: AtWork(agents[taker], acts[(ticket_id, taker)]) for ticket_id, taker in takers.items()
            if (ticket_id, taker) in acts}


def barred_from_judging(ticket: Ticket, team: Team) -> int | None:
    """Return who may neither hold nor judge this ticket's retest; None with the setting off or no retest."""
    return ticket.ready_by_id if team.bars_the_fixer and ticket.status == "awaiting_retest" else None


def is_barred_from_judging(ticket: Ticket, person: Person, team: Team) -> bool:
    """Return whether this person or agent is who may not judge the ticket, or that person's agent."""
    return barred_from_judging(ticket, team) in (person.id, worker_id(person))


def retests_the_fixer_holds(session: Session) -> int:
    """Return how many waiting retests the person who marked them ready holds and is here for, in the session's project. Two queries."""
    team = team_of(session)
    rows = session.execute(select(Ticket, ticket_pool_owner()).where(
        Ticket.status == "awaiting_retest", Ticket.ready_by_id.is_not(None))).all()
    return sum(1 for ticket, owner in rows
               if answer_holder(ticket, owner, team) == ticket.ready_by_id and team.here(ticket.ready_by_id))


def answer_holder(ticket: Ticket, pool_owner_id: int | None, team: Team) -> int | None:
    """Return who holds a ticket's question or its retest: whom an owner assigned it to, else its pool's owner.

    A retest goes to the pool's owner only while they hold the tester role; otherwise no one holds it until an owner
    assigns it. Nor does it reach whoever the fixer-does-not-judge setting bars from judging it, so the owners assign it. The
    ball and the lock read this one rule.
    """
    barred = barred_from_judging(ticket, team)
    if ticket.answer_assignee_id is not None:
        return None if ticket.answer_assignee_id == barred else ticket.answer_assignee_id
    if ticket.status == "needs_info" or (pool_owner_id in team.testers and pool_owner_id != barred):
        return pool_owner_id
    return None


def work_holder(session: Session, ticket: Ticket, team: Team) -> int | None:
    """Return who holds the work a ticket's status is about, for the lock; None means whoever the table admits may act.

    The retest's holder while the ticket awaits its retest, else the fix's (`assignee_id`); `team` is the project's.
    A person who has left holds no retest. No query for a fix; one for a retest.
    """
    if ticket.status != "awaiting_retest":
        return ticket.assignee_id
    pool_owner_id = session.scalar(select(ticket_pool_owner()).where(Ticket.id == ticket.id))
    holder = answer_holder(ticket, pool_owner_id, team)
    return holder if holder in team.members else None


# The open statuses whose holder is the answer's (a question or a retest), read by `answer_holder`.
HOLDER_STATUSES = ("needs_info", "awaiting_retest")


def holder_of_ticket(ticket: Ticket, pool_owner_id: int, team: Team) -> int | None:
    """Return who holds a ticket now, as the tickets page's "Held by" names them.

    The fix's holder in its fix's statuses, the answer's holder for a question or a retest, no one for a closed or
    deferred ticket. A person who is no member holds nothing.
    """
    if ticket.status in FIX_STATUSES:
        holder = ticket.assignee_id
    elif ticket.status in HOLDER_STATUSES:
        holder = answer_holder(ticket, pool_owner_id, team)
    else:
        return None
    return holder if holder in team.members else None


def holders_of_tickets(session: Session, tickets: list[Ticket], team: Team) -> dict[int, tuple[int | None, int]]:
    """Return {ticket id: (its holder, its pool's owner)} for the tickets of the session's project, whose team is `team`.

    One query, none for none.
    """
    if not tickets:
        return {}
    owners = dict(session.execute(select(Ticket.id, ticket_pool_owner()).where(Ticket.id.in_([t.id for t in tickets]))).all())
    return {t.id: (holder_of_ticket(t, owners[t.id], team), owners[t.id]) for t in tickets}


def tickets_held_by(session: Session, person_ids: list[int]) -> dict[int, list[str]]:
    """Return {person id: the codes of the open tickets they hold now, in ticket order} for these people, in the session's project.

    The "Held by" rule (`holder_of_ticket`) read for many people at once: a fix in its fix's statuses, a question or a
    retest that waits for the person's answer. The rule reads the team, so it runs over the open tickets, never over
    history. Two queries, the team's included, none for no one; a person who holds nothing is not a key.
    """
    if not person_ids:
        return {}
    wanted = set(person_ids)
    rows = session.execute(select(Ticket, ticket_pool_owner()).where(Ticket.status.in_(OPEN_STATUSES))
                           .order_by(Ticket.id)).all()
    team = team_of(session)
    held: dict[int, list[str]] = {}
    for ticket, pool_owner_id in rows:
        holder = holder_of_ticket(ticket, pool_owner_id, team)
        if holder in wanted:
            held.setdefault(holder, []).append(ticket.code)
    return held


def ticket_ball(ticket: Ticket, pool_owner_id: int, team: Team) -> Ball:
    """Return whose turn a ticket is: one person, or the owners, or both while a holder is away.

    The fix's holder while it is new, in progress or reopened, else its pool's owner; the question's or the retest's
    holder, else the pool's owner (for a retest, when they hold the tester role); and the owners for whoever is away or
    has left; a question's members mentioned hold it beside its holder, the first of whom acts.
    """
    if ticket.status not in OPEN_STATUSES:
        return NO_BALL
    pool_owner = pool_owner_id if team.here(pool_owner_id) else None
    if ticket.status in FIX_STATUSES:
        if team.here(ticket.assignee_id):
            return Ball(frozenset({ticket.assignee_id}), False)
        if ticket.assignee_id is not None:  # its holder is away or has left: the pool's owner and the owners
            return Ball(frozenset({pool_owner}) if pool_owner else frozenset(), True)
        return Ball(frozenset({pool_owner}), False) if pool_owner else Ball(frozenset(), True)
    answerer = answer_holder(ticket, pool_owner_id, team)
    people = {p for p in (answerer, *(ticket.asked_ids if ticket.status == "needs_info" else ())) if team.here(p)}
    return Ball(frozenset(people), False) if people else Ball(frozenset(), True)


def ball_of(session: Session, ticket: Ticket, team: Team) -> Ball:
    """Return whose turn one ticket is, in the session's project, whose team is `team`. One query."""
    pool_owner_id = session.scalar(select(ticket_pool_owner()).where(Ticket.id == ticket.id))
    return ticket_ball(ticket, pool_owner_id, team)


def tickets_waiting_for(session: Session, person: Person, by_project: dict[int, Team],
                        project_ids: list[int] | None = None) -> list[tuple[Ticket, Ball, int]]:
    """Return the open tickets whose ball is the person's, each with its ball and its pool's owner, oldest first.

    In the session's project, or in these projects; `by_project` holds their teams (`team.teams`). One query however
    many tickets: the open tickets with their pool's owner.
    """
    stmt = select(Ticket, ticket_pool_owner()).where(Ticket.status.in_(OPEN_STATUSES)).order_by(Ticket.id)
    if project_ids is not None:
        stmt = stmt.where(Ticket.project_id.in_(project_ids))
    rows = session.execute(stmt).all()
    return [(ticket, ball, pool_owner_id) for ticket, pool_owner_id in rows
            if (team := by_project.get(ticket.project_id))
            and (ball := ticket_ball(ticket, pool_owner_id, team)).waits_for(person.id, team)]
