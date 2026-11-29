"""The team and My performance: what each member did in the period. Nothing is written."""
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, aliased

from app.rounds.models import CheckState, Result, Round
from app.tickets.models import Ticket, TimelineEvent
from app.tickets.transitions import READY_EVENT
from app.tickets.transitions import VERDICTS_BACK as BACK
from app.tickets.transitions import VERDICTS_HELD as HELD
from app.checks.models import Check
from app.identity.models import Person
from app.reports.shapes import FixesMonth, MyPerformance, TeamCard, TeamReport
from app.projects import memberships
from app.identity.people import display_name
from app.rounds.counted import latest_of_rounds
from app.reports.report_filters import percent

# The calendar months "Fixes each month" draws, this month the last.
MONTHS = 4


def _fixes(session: Session, since: datetime) -> dict[str, Counter]:
    """Return each measure of the fixes and verdicts since then, by person, walking each ticket's events. One query.

    A fix is first when no fix of its ticket came before it, the period's start or not.
    """
    earlier = aliased(TimelineEvent)
    fixed_before = exists().where(earlier.ticket_id == TimelineEvent.ticket_id, earlier.event_type == READY_EVENT,
                                  earlier.id < TimelineEvent.id)
    stmt = (select(TimelineEvent.ticket_id, TimelineEvent.done_by, TimelineEvent.event_type, fixed_before)
            .where(TimelineEvent.event_type.in_((READY_EVENT, *HELD, *BACK)), TimelineEvent.created_at >= since)
            .order_by(TimelineEvent.ticket_id, TimelineEvent.id))
    out = {name: Counter() for name in ("fixes", "retests", "judged", "back", "first", "right")}
    waiting = {}
    for ticket, done_by, kind, had_a_fix in session.execute(stmt):
        if kind == READY_EVENT:
            out["fixes"][done_by] += 1
            waiting[ticket] = (done_by, not had_a_fix)
            continue
        out["retests"][done_by] += 1
        fixer, was_first = waiting.pop(ticket, (None, False))
        if fixer is not None:
            out["judged"][fixer] += 1
            out["back"][fixer] += kind in BACK
            out["first"][fixer] += was_first
            out["right"][fixer] += was_first and kind in HELD
    return out


def _cards(session: Session, members: list, lang: str, since: datetime) -> list[TeamCard]:
    """Return a card for each member, each human then their agents. Four queries however many members."""
    recent = select(Round.id).where(Round.started_at >= since)
    results = dict(session.execute(select(Result.tester_id, func.count()).where(latest_of_rounds(recent))
                                   .group_by(Result.tester_id)).all())
    opened = dict(session.execute(select(Ticket.created_by, func.count()).where(Ticket.created_at >= since)
                                  .group_by(Ticket.created_by)).all())
    unclear = Counter(session.scalars(select(Check.created_by).join(CheckState, CheckState.check_id == Check.id)
                                      .where(CheckState.outcome == "unclear", CheckState.round_id.in_(recent))))
    measures = _fixes(session, since)
    owners = {person.id: person for person, _, _ in members}

    def card(person: Person, roles: list[str]) -> TeamCard:
        i = person.id
        owner = owners.get(person.owner_id)
        return TeamCard(id=i, name=display_name(person, lang), kind=person.kind,
                        owner=display_name(owner, lang) if owner else None, roles=roles, results=results.get(i, 0),
                        opened=opened.get(i, 0), retests=measures["retests"][i], fixes=measures["fixes"][i],
                        back_percent=percent(measures["back"][i], measures["judged"][i]),
                        first_time_right_percent=percent(measures["right"][i], measures["first"][i]),
                        unclear_checks=unclear[i])

    humans = sorted((m for m in members if m[0].owner_id is None), key=lambda m: m[0].name)
    out = []
    for human, roles, _ in humans:
        out.append(card(human, roles))
        out += [card(p, r) for p, r, _ in members if p.owner_id == human.id]
    return out


def team(session: Session, lang: str, days: int, now: datetime) -> TeamReport:
    """Return every member's card."""
    return TeamReport(cards=_cards(session, memberships.members(session), lang, now - timedelta(days=days)))


def _months(today: date) -> list[date]:
    """Return the first days of the last 4 calendar months, oldest first."""
    year, month = today.year, today.month
    out = []
    for _ in range(MONTHS):
        out.insert(0, date(year, month, 1))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return out


def my_performance(session: Session, person: Person, lang: str, days: int, now: datetime,
                   zone: ZoneInfo) -> MyPerformance:
    """Return the person's card, their agents', and their fixes each month, by the months of their time `zone`.

    A fixed number of queries.
    """
    today = now.astimezone(zone).date()
    members = [m for m in memberships.members(session) if person.id in (m[0].id, m[0].owner_id)]
    is_agent = {m[0].id: m[0].owner_id is not None for m in members}
    months = _months(today)
    first = datetime.combine(months[0], datetime.min.time(), zone)
    mine, agents = Counter(), Counter()
    stmt = select(TimelineEvent.done_by, TimelineEvent.created_at).where(
        TimelineEvent.event_type == READY_EVENT, TimelineEvent.created_at >= first, TimelineEvent.done_by.in_(is_agent))
    for done_by, at in session.execute(stmt):
        (agents if is_agent[done_by] else mine)[at.astimezone(zone).date().replace(day=1)] += 1
    return MyPerformance(cards=_cards(session, members, lang, now - timedelta(days=days)),
                         months=[FixesMonth(month=m, mine=mine[m], agents=agents[m]) for m in months])
