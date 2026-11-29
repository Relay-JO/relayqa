"""The tickets' flow: where tickets wait and how long they take. Nothing is written."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.infrastructure.catalog import OPEN_STATUSES, TICKET_STATUSES
from app.infrastructure.models import Severity
from app.tickets.models import Ticket, TimelineEvent
from app.tickets.transitions import VERDICT_CLOSE_REASONS
from app.tickets.transitions import VERDICTS_BACK as BACK
from app.tickets.transitions import VERDICTS_HELD as HELD
from app.reports.shapes import FlowOldest, FlowReport, FlowSeverity, FlowStatus, FlowWeek
from app.reports.report_filters import ReportFilter, choices, of_tickets, percent

# The weeks the opened and closed bars and the came-back line draw, this week the last.
WEEKS = 8
# The open tickets "Oldest" lists.
OLDEST = 50


def _week_starts(today: date) -> list[date]:
    """Return the Mondays of the last 8 weeks, oldest first, this week's last."""
    monday = today - timedelta(days=today.weekday())
    return [monday - timedelta(weeks=WEEKS - 1 - i) for i in range(WEEKS)]


def _verdicts(session: Session, conditions: list, since: datetime) -> list:
    """Return (the time, the event type) of each verdict since then. One query."""
    return session.execute(select(TimelineEvent.created_at, TimelineEvent.event_type)
                           .join(Ticket, Ticket.id == TimelineEvent.ticket_id)
                           .where(TimelineEvent.event_type.in_(HELD + BACK), TimelineEvent.created_at >= since, *conditions)).all()


def _weeks(session: Session, conditions: list, starts: list[date], zone: ZoneInfo, verdicts: list) -> list[FlowWeek]:
    """Return the 8 weeks, each opened, closed and came back in the reader's zone. Two queries."""
    first = datetime.combine(starts[0], datetime.min.time(), zone)
    opened = session.scalars(select(Ticket.created_at).where(Ticket.created_at >= first, *conditions)).all()
    closed = session.scalars(select(Ticket.closed_at).where(Ticket.closed_at >= first, *conditions)).all()

    def week_of(at: datetime) -> date:
        day = at.astimezone(zone).date()
        return day - timedelta(days=day.weekday())

    made, shut, held, back = defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int)
    for at in opened:
        made[week_of(at)] += 1
    for at in closed:
        shut[week_of(at)] += 1
    for at, kind in verdicts:
        (back if kind in BACK else held)[week_of(at)] += 1
    return [FlowWeek(start=s, opened=made[s], closed=shut[s], came_back_percent=percent(back[s], back[s] + held[s]))
            for s in starts]


def _shares(session: Session, conditions: list, since: datetime) -> dict[str, int]:
    """Return {open status: its share of the time of the tickets closed since then}. One query."""
    stmt = (select(TimelineEvent.ticket_id, TimelineEvent.to_status, TimelineEvent.created_at)
            .join(Ticket, Ticket.id == TimelineEvent.ticket_id)
            .where(TimelineEvent.to_status.is_not(None), Ticket.closed_at >= since, *conditions)
            .order_by(TimelineEvent.ticket_id, TimelineEvent.id))
    spent: dict[str, float] = defaultdict(float)
    was = None
    for ticket_id, status, at in session.execute(stmt):
        if was is not None and was[0] == ticket_id and was[1] in OPEN_STATUSES:
            spent[was[1]] += (at - was[2]).total_seconds()
        was = (ticket_id, status, at)
    whole = sum(spent.values())
    return {status: round(seconds * 100 / whole) for status, seconds in spent.items()} if whole else {}


def _severities(session: Session, conditions: list, since: datetime) -> list[FlowSeverity]:
    """Return the median and the P90 of each severity, in its order, over the tickets closed "fixed" or "done". One query."""
    days = func.extract("epoch", Ticket.closed_at - Ticket.created_at) / 86400
    stmt = (select(Ticket.severity, func.percentile_cont(.5).within_group(days), func.percentile_cont(.9).within_group(days))
            .join(Severity, Severity.code == Ticket.severity)
            .where(Ticket.closed_at >= since, Ticket.close_reason.in_(VERDICT_CLOSE_REASONS), *conditions)
            .group_by(Ticket.severity, Severity.sort_order).order_by(Severity.sort_order))
    return [FlowSeverity(severity=code, median_days=round(m, 1), p90_days=round(p, 1)) for code, m, p in session.execute(stmt)]


def flow(session: Session, picked: ReportFilter, days: int, now: datetime, zone: ZoneInfo) -> FlowReport:
    """Return the report: ten queries however many tickets the project holds. The weeks are the reader's, in `zone`."""
    since = now - timedelta(days=days)
    conditions = of_tickets(picked)
    starts = _week_starts(now.astimezone(zone).date())
    first = datetime.combine(starts[0], datetime.min.time(), zone)
    verdicts = _verdicts(session, conditions, min(since, first))
    in_period = [kind for at, kind in verdicts if at >= since]
    back = sum(kind in BACK for kind in in_period)
    shares = _shares(session, conditions, since)
    now_open = dict(session.execute(select(Ticket.status, func.count()).where(Ticket.status.in_(OPEN_STATUSES), *conditions)
                                    .group_by(Ticket.status)).all())
    statuses = [FlowStatus(status=code, open_now=now_open.get(code, 0), share_percent=shares.get(code, 0))
                for code, *_ in TICKET_STATUSES if code in OPEN_STATUSES]
    # the columns the list uses alone, as found after release reads: steps stay unread
    old = session.execute(select(Ticket.code, Ticket.kind, Ticket.title, Ticket.status, Ticket.severity, Ticket.created_at)
                          .where(Ticket.status.in_(OPEN_STATUSES), *conditions).order_by(Ticket.created_at, Ticket.id).limit(OLDEST)).all()
    return FlowReport(
        choices=choices(session),
        closed_count=session.scalar(select(func.count()).select_from(Ticket).where(Ticket.closed_at >= since, *conditions)) or 0,
        came_back=back, judged=len(in_period), came_back_percent=percent(back, len(in_period)),
        weeks=_weeks(session, conditions, starts, zone, verdicts), statuses=statuses, severities=_severities(session, conditions, since),
        oldest=[FlowOldest(code=t.code, kind=t.kind, title=t.title, status=t.status, severity=t.severity,
                           age_days=(now - t.created_at).days) for t in old])
