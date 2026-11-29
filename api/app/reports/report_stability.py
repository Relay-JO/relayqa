"""The checks' stability report: the stored patterns, a page of them, and what no round took.

A check's pattern in a window is worked out by the rules and stored by `tickets/stability_patterns.py` (
worked out on each read, 5,000 unstable checks took 1,306ms). The report reads a page of the stored rows. Nothing here
writes.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.tickets.models import CheckPattern
from app.rounds.models import CheckState, Round
from app.checks.models import Check, CheckVersion
from app.reports.shapes import StabilityCheck, StabilityReport, StabilityStrip, UntakenCheck, UpkeepCheck
from app.tickets.shapes import StabilityPattern
from app.checks.tree import is_live
from app.reports.report_filters import ReportFilter, choices, of_rounds
from app.tickets.stability_patterns import PATTERNS, ROUNDS, same

# A check with no result in this many days is one no round took; the two long lists show this many.
UNTAKEN_DAYS = 120
LISTED = 50


@dataclass(frozen=True)
class Unstable:
    """What `unstable_checks` answers for a check: where it lives and its pattern."""
    node_id: int
    pattern: StabilityPattern


def _current():
    """Return the join condition "this version is the check's current text"."""
    return and_(CheckVersion.check_id == Check.id, CheckVersion.version == Check.current_version)


# ── the rules ──


# ── the report ──


def _stored(picked: ReportFilter):
    """Return the condition on CheckPattern for the window the filter makes, its check live."""
    return and_(same(CheckPattern.environment_id, picked.environment_id),
                same(CheckPattern.release_id, picked.release_id), is_live())


def unstable_checks(session: Session, picked: ReportFilter) -> dict[int, Unstable]:
    """Return {check id: where it lives and its pattern} for every live check with a pattern in the filter's window.

    One query; hot spots reads it too, so the two pages agree.
    """
    stmt = (select(CheckPattern.check_id, Check.node_id, CheckPattern.rank)
            .join(Check, Check.id == CheckPattern.check_id).where(_stored(picked)))
    return {check_id: Unstable(node_id, PATTERNS[rank]) for check_id, node_id, rank in session.execute(stmt)}


def _windows(session: Session, picked: ReportFilter) -> dict[int | None, list[Round]]:
    """Return each environment's last 5 closed rounds the filter admits, oldest first. One query."""
    place = func.row_number().over(partition_by=Round.environment_id, order_by=Round.number.desc()).label("place")
    ranked = select(Round.id, place).where(Round.status == "closed", *of_rounds(picked)).subquery()
    stmt = select(Round).join(ranked, ranked.c.id == Round.id).where(ranked.c.place <= ROUNDS).order_by(Round.number)
    windows: dict[int | None, list[Round]] = defaultdict(list)
    for rnd in session.scalars(stmt):
        windows[rnd.environment_id].append(rnd)
    return windows


def _page(session: Session, picked: ReportFilter, pattern: StabilityPattern | None, offset: int, limit: int,
          windows: dict[int | None, list[Round]], environment_names: dict[int, str]) -> list[StabilityCheck]:
    """Return a page of the checks under the pattern, gravest first, each with a strip an environment. Two queries."""
    stmt = (select(Check.id, Check.code, CheckVersion.element, CheckPattern.rank)
            .join(Check, Check.id == CheckPattern.check_id).join(CheckVersion, _current()).where(_stored(picked))
            .order_by(CheckPattern.rank, Check.code).offset(offset).limit(limit))
    if pattern is not None:
        stmt = stmt.where(CheckPattern.rank == PATTERNS.index(pattern))
    page = session.execute(stmt).all()
    ids = [r.id for found in windows.values() for r in found]
    outcome = dict(((r, c), o) for r, c, o in session.execute(
        select(CheckState.round_id, CheckState.check_id, CheckState.outcome)
        .where(CheckState.round_id.in_(ids), CheckState.check_id.in_([row[0] for row in page])))) if page else {}

    def strips(check_id: int) -> list[StabilityStrip]:
        found = []
        for environment, rounds in windows.items():
            cells = [outcome.get((r.id, check_id)) for r in rounds]
            if any(cells):
                found.append(StabilityStrip(environment=environment_names.get(environment),
                                            cells=[None] * (ROUNDS - len(cells)) + cells))
        return found

    return [StabilityCheck(code=code, element=element, pattern=PATTERNS[rank], strips=strips(check_id))
            for check_id, code, element, rank in page]


def _upkeep(session: Session) -> list[UpkeepCheck]:
    """Return the checks with the most versions, each with the reason given most often. Two queries."""
    top = session.execute(select(Check.id, Check.code, CheckVersion.element, Check.current_version)
                          .join(CheckVersion, _current()).where(Check.current_version > 1, is_live())
                          .order_by(Check.current_version.desc(), Check.code).limit(LISTED)).all()
    reasons: dict[int, Counter] = defaultdict(Counter)
    stmt = select(CheckVersion.check_id, CheckVersion.change_reason).where(
        CheckVersion.check_id.in_([t[0] for t in top]), CheckVersion.change_reason.is_not(None))
    for check_id, reason in session.execute(stmt):
        reasons[check_id][reason] += 1
    return [UpkeepCheck(code=code, element=element, versions=versions,
                        reason=reasons[i].most_common(1)[0][0] if reasons[i] else None)
            for i, code, element, versions in top]


def _untaken(session: Session, picked: ReportFilter, now: datetime) -> tuple[list[UntakenCheck], int]:
    """Return the first 50 checks with no result in 120 days, by code, and how many there are. Three queries."""
    since = now - timedelta(days=UNTAKEN_DAYS)
    recent = (select(CheckState.check_id).join(Round, Round.id == CheckState.round_id)
              .where(Round.started_at >= since, *of_rounds(picked)))
    # A check written inside the window has not waited 120 days yet: the page says "4 months or more".
    untaken = and_(is_live(), Check.created_at < since, Check.id.not_in(recent))
    total = session.scalar(select(func.count()).select_from(Check).where(untaken)) or 0
    first = session.execute(select(Check.id, Check.code, CheckVersion.element).join(CheckVersion, _current())
                            .where(untaken).order_by(Check.code).limit(LISTED)).all()
    # each listed check's newest state, by ix_check_states_check_tested: every state row of the 50 was 1,438 buffers
    # of a scan that grew with the rounds closed
    newest = (select(CheckState.tested_at).where(CheckState.check_id == Check.id, CheckState.tested_at.is_not(None))
              .order_by(CheckState.tested_at.desc()).limit(1).scalar_subquery())
    last = dict(session.execute(select(Check.id, newest).where(Check.id.in_([f[0] for f in first]))).all())
    return [UntakenCheck(code=code, element=element, last_tested_at=last.get(i)) for i, code, element in first], total


def stability(session: Session, picked: ReportFilter, pattern: StabilityPattern | None, offset: int, limit: int,
              now: datetime, environment_names: dict[int, str]) -> StabilityReport:
    """Return the report with a page of the checks: a fixed number of queries however many checks or rounds."""
    windows = _windows(session, picked)
    deepest = max((len(rounds) for rounds in windows.values()), default=0)
    counts = dict.fromkeys(PATTERNS, 0)
    for rank, count in session.execute(select(CheckPattern.rank, func.count()).join(Check, Check.id == CheckPattern.check_id)
                                       .where(_stored(picked)).group_by(CheckPattern.rank)):
        counts[PATTERNS[rank]] = count
    untaken, total = _untaken(session, picked, now)
    return StabilityReport(
        choices=choices(session), enough=deepest >= ROUNDS, closed_rounds=deepest, counts=counts,
        total=counts[pattern] if pattern else sum(counts.values()),
        checks=_page(session, picked, pattern, offset, limit, windows, environment_names),
        upkeep=_upkeep(session), untaken=untaken, untaken_total=total)
