"""Hot spots: every section by what went wrong in it. Nothing is written."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.rounds.models import Round, RoundProgress
from app.tickets.models import Ticket
from app.checks.models import Check, Node
from app.reports.shapes import HotSection, HotSpotsReport
from app.checks.tree import is_live
from app.reports.report_filters import ReportFilter, choices, of_rounds, of_tickets, sections_by_node
from app.reports.report_stability import unstable_checks


def _failures(session: Session, picked: ReportFilter, since: datetime) -> dict[int, int]:
    """Return {place id: its failures in the rounds started since then}, from the balances. One query."""
    stmt = (select(RoundProgress.node_id, func.sum(RoundProgress.failed)).join(Round, Round.id == RoundProgress.round_id)
            .where(Round.started_at >= since, *of_rounds(picked)).group_by(RoundProgress.node_id))
    return {node: int(failed) for node, failed in session.execute(stmt)}


def _tickets(session: Session, picked: ReportFilter, since: datetime) -> tuple[Counter, Counter]:
    """Return how many bugs each place had since then, and how many of them were found outside the rounds. One query."""
    by_hand = Ticket.opened_by_result_id.is_(None)
    stmt = (select(Ticket.node_id, by_hand, func.count())
            .where(Ticket.kind == "bug", Ticket.created_at >= since, Ticket.node_id.is_not(None), *of_tickets(picked))
            .group_by(Ticket.node_id, by_hand))
    every, outside = Counter(), Counter()
    for node, outside_the_rounds, count in session.execute(stmt):
        every[node] += count
        if outside_the_rounds:
            outside[node] += count
    return every, outside


def _worst_branches(failures: dict[int, int], section_of: dict[int, Node]) -> dict[int, int]:
    """Return {section id: the place under it, not itself, with the most failures}."""
    worst: dict[int, tuple[int, int]] = {}
    for node, value in failures.items():
        section = section_of.get(node)
        if section and node != section.id and value > worst.get(section.id, (0, 0))[0]:
            worst[section.id] = (value, node)
    return {section: node for section, (_, node) in worst.items()}


def hot_spots(session: Session, picked: ReportFilter, days: int, now: datetime) -> HotSpotsReport:
    """Return every active section, the hottest first: a fixed number of queries however many rows the project holds."""
    since = now - timedelta(days=days)
    section_of = sections_by_node(session)
    titles = dict(session.execute(select(Node.id, Node.title)).all())
    failures = _failures(session, picked, since)
    every, outside = _tickets(session, picked, since)
    checks = dict(session.execute(select(Check.node_id, func.count()).where(is_live()).group_by(Check.node_id)).all())
    swings = Counter(unstable.node_id for unstable in unstable_checks(session, picked).values())
    totals: dict[int, Counter] = defaultdict(Counter)
    for name, values in (("failures", failures), ("tickets", every), ("outside", outside), ("checks", checks),
                         ("swings", swings)):
        for node, value in values.items():
            if node in section_of:
                totals[section_of[node].id][name] += value
    worst = _worst_branches(failures, section_of)

    def row(section: Node) -> HotSection:
        t = totals[section.id]
        return HotSection(id=section.id, title=section.title, checks=t["checks"], tickets=t["tickets"], failures=t["failures"],
                          swings=t["swings"], outside=t["outside"], heat=t["tickets"] + t["failures"] + t["swings"] + t["outside"],
                          branch=titles[worst[section.id]] if section.id in worst else None)

    sections = {s.id: s for s in section_of.values() if s.is_active}
    rows = sorted((row(s) for s in sections.values()), key=lambda r: (-r.heat, r.title))
    return HotSpotsReport(choices=choices(session), sections=rows)
