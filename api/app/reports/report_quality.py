"""The project and its quality: closed rounds side by side, read from the balances. Nothing is written."""
from sqlalchemy import ColumnElement, Select, and_, case, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.rounds.models import Round
from app.tickets.models import Ticket
from app.checks.models import Check, CheckVersion
from app.releases.models import Release
from app.projects.models import Environment
from app.reports.shapes import FoundAfterRelease, QualityRegression, QualityReport, QualityRound
from app.tickets.found import found_round
from app.rounds.progress import not_checked, pass_rate, progress_of_rounds
from app.reports.report_filters import ReportFilter, choices, of_rounds, sections_by_node
from app.rounds.rounds import rounds_and_the_round_before
from app.views.round_compare import regressions_by_round

# A list's first rows on the page; its total is sent beside it.
LISTED = 50


def _closed_rounds(session: Session, picked: ReportFilter, count: int) -> list[Round]:
    """Return the newest closed rounds the filter admits, oldest first. One query."""
    stmt = select(Round).where(Round.status == "closed", *of_rounds(picked)).order_by(Round.number.desc()).limit(count)
    return list(reversed(session.scalars(stmt).all()))


def _rounds_before(session: Session, rounds: list[Round]) -> dict[int, int]:
    """Return {round id: the round before it on its environment}, filtered or not, for those with one. One query."""
    pairs = rounds_and_the_round_before()
    wanted = [r.id for r in rounds]
    return {i: b for i, b in session.execute(select(pairs.c.id, pairs.c.before).where(pairs.c.id.in_(wanted))) if b}


def _opened_by_round(session: Session, ids: list[int]) -> dict[int, int]:
    """Return {round id: how many tickets its results opened}. One query."""
    found = found_round()
    return dict(session.execute(select(found, func.count()).select_from(Ticket).where(found.in_(ids)).group_by(found)).all())


def _regressions(session, last: Round | None, ids: list[int], sections, environment: str | None) -> list[QualityRegression]:
    """Return the last round's first 50 regressions, by code. One query, none for none."""
    if not ids:
        return []
    current = (CheckVersion.check_id == Check.id) & (CheckVersion.version == Check.current_version)
    stmt = (select(Check.code, CheckVersion.element, Check.node_id).join(CheckVersion, current)
            .where(Check.id.in_(ids)).order_by(Check.code).limit(LISTED))
    return [QualityRegression(code=code, element=element, section=sections[node].title if node in sections else None,
                              round_number=last.number, environment=environment)
            for code, element, node in session.execute(stmt)]


def _found_after_release(picked: ReportFilter) -> tuple[Select, ColumnElement[bool]]:
    """Return the statement over the bugs found after a release, and the condition that tells an approximate one.

    Exact and approximate are the glossary's (§ Found after release), worked out in the database: a bug that names a
    released release and opened after it is exact; one that names none and that no result opened is matched to the
    newest release released at or before it. A filter by release keeps the bugs matched to that release.
    """
    named = aliased(Release)
    # each released release with the moment the next one was released: a bug between the two is matched to it, so
    # the releases are read once, never once a bug
    spans = (select(Release.id, Release.name, Release.released_at,
                    func.lead(Release.released_at).over(order_by=(Release.released_at, Release.id)).label("until"))
             .where(Release.released_at.is_not(None)).subquery("spans"))
    exact = and_(named.id.is_not(None), Ticket.created_at > named.released_at)
    approximate = and_(Ticket.found_in_release_id.is_(None), Ticket.opened_by_result_id.is_(None),
                       spans.c.id.is_not(None))
    release_id = case((exact, named.id), else_=spans.c.id)
    stmt = (select(Ticket.code, Ticket.kind, Ticket.title, Ticket.node_id, Ticket.created_at,
                   case((exact, named.name), else_=spans.c.name).label("release"),
                   case((exact, named.released_at), else_=spans.c.released_at).label("released_at"),
                   approximate.label("approximate"))
            .select_from(Ticket)
            .outerjoin(named, and_(named.id == Ticket.found_in_release_id, named.released_at.is_not(None)))
            .outerjoin(spans, and_(Ticket.created_at >= spans.c.released_at,
                                   or_(spans.c.until.is_(None), Ticket.created_at < spans.c.until)))
            .where(Ticket.kind == "bug", or_(exact, approximate)))
    if picked.release_id is not None:
        stmt = stmt.where(release_id == picked.release_id)
    return stmt, approximate


def _after_release_listed(session: Session, picked: ReportFilter, sections) -> tuple[list[FoundAfterRelease], int, int]:
    """Return the first 50 bugs found after a release, newest first, how many there are, and how many are approximate.

    Two queries: the 50 listed, and the two totals counted in the database.
    """
    stmt, approximate = _found_after_release(picked)
    listed = session.execute(stmt.order_by(Ticket.id.desc()).limit(LISTED)).all()
    total, approximates = session.execute(stmt.with_only_columns(func.count(), func.count().filter(approximate))).one()
    return [FoundAfterRelease(
        code=row.code, kind=row.kind, title=row.title,
        section=sections[row.node_id].title if row.node_id in sections else None,
        release=row.release, days_after=(row.created_at - row.released_at).days, approximate=row.approximate)
        for row in listed], total, approximates


def quality(session: Session, picked: ReportFilter, count: int) -> QualityReport:
    """Return the report: a fixed number of queries however many rounds, checks or tickets it holds."""
    rounds = _closed_rounds(session, picked, count)
    ids = [r.id for r in rounds]
    counts = progress_of_rounds(session, ids)
    regressed = regressions_by_round(session, _rounds_before(session, rounds))
    opened = _opened_by_round(session, ids)
    releases = dict(session.execute(select(Release.id, Release.name)).all())
    environments = dict(session.execute(select(Environment.id, Environment.name)).all())
    sections = sections_by_node(session)
    last = rounds[-1] if rounds else None

    def row(r: Round) -> QualityRound:
        c = counts[r.id]
        return QualityRound(id=r.id, number=r.number, release=releases.get(r.release_id),
                            environment=environments.get(r.environment_id), build=r.build, passed=c.passed, failed=c.failed,
                            noted=c.noted, blocked=c.blocked, not_checked=not_checked(c),
                            pass_rate=pass_rate(c), opened_tickets=opened.get(r.id, 0),
                            regressions=len(regressed.get(r.id, [])), days=max(1, (r.closed_at - r.started_at).days))

    after, after_total, approximate = _after_release_listed(session, picked, sections)
    return QualityReport(
        choices=choices(session), rounds=[row(r) for r in rounds],
        regressions=_regressions(session, last, regressed.get(last.id, []) if last else [], sections,
                                 environments.get(last.environment_id) if last else None),
        found_after_release=after, found_after_release_total=after_total, found_after_release_approximate=approximate)
