"""The reports: each a read of its own, and each downloaded as an Excel file."""
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.projects.world import InProject
from app.infrastructure import permissions
from app.infrastructure.db import utcnow
from app.projects.models import Environment
from app.infrastructure.i18n import text
from app.reports.shapes import (
    FlowReport, HotSpotsReport, MyPerformance, QualityReport, ReportChoices, ReportFile, ReportName, StabilityReport,
    TeamReport,
)
from app.tickets.shapes import StabilityPattern
from app.reports import report_file as file_engine
from app.reports import report_flow as flow_engine
from app.reports import report_hot_spots as hot_spots_engine
from app.reports import report_quality as quality_engine
from app.reports import report_stability as stability_engine
from app.reports import report_team as team_engine
from app.identity.accounts import zone_of
from app.reports.report_filters import ReportFilter
from app.reports.shapes import RoundReport
from app.reports import reports
from app.rounds import rounds as engine


def report_quality(ctx: InProject, release_id: int | None, environment_id: int | None, rounds: int) -> QualityReport:
    """Return the project and its quality, narrowed by release and environment, over the newest closed rounds."""
    permissions.require(ctx.person, ctx.roles, "report_quality")
    return quality_engine.quality(ctx.session, ReportFilter(release_id, environment_id), rounds)


def report_flow(ctx: InProject, release_id: int | None, environment_id: int | None, days: int) -> FlowReport:
    """Return the tickets' flow over the last days."""
    permissions.require(ctx.person, ctx.roles, "report_flow")
    return _flow(ctx, release_id, environment_id, days, zone_of(ctx.session, ctx.person))


def _flow(ctx: InProject, release_id: int | None, environment_id: int | None, days: int, zone: ZoneInfo) -> FlowReport:
    """Return the tickets' flow over the last days by the person's time `zone`, their right to it checked."""
    return flow_engine.flow(ctx.session, ReportFilter(release_id, environment_id), days, utcnow(), zone)


# The checks a page of the stability report holds when the request names none: the pager's first size.
STABILITY_PAGE = 10


def report_stability(ctx: InProject, release_id: int | None, environment_id: int | None, *,
                     pattern: StabilityPattern | None = None, offset: int = 0,
                     limit: int = STABILITY_PAGE) -> StabilityReport:
    """Return the checks' stability, narrowed by release and environment, with a page of the checks under the pattern."""
    permissions.require(ctx.person, ctx.roles, "report_stability")
    names = dict(ctx.session.execute(select(Environment.id, Environment.name)).all())
    return stability_engine.stability(ctx.session, ReportFilter(release_id, environment_id), pattern, offset, limit,
                                      utcnow(), names)


def report_hot_spots(ctx: InProject, release_id: int | None, environment_id: int | None, days: int) -> HotSpotsReport:
    """Return hot spots over the last days."""
    permissions.require(ctx.person, ctx.roles, "report_hot_spots")
    return hot_spots_engine.hot_spots(ctx.session, ReportFilter(release_id, environment_id), days, utcnow())


def report_team(ctx: InProject, days: int) -> TeamReport:
    """Return every member's numbers: a project's owners alone."""
    permissions.require(ctx.person, ctx.roles, "report_team")
    return team_engine.team(ctx.session, ctx.lang, days, utcnow())


def report_my_performance(ctx: InProject, days: int) -> MyPerformance:
    """Return the numbers of the person who asks, and of their agents."""
    permissions.require(ctx.person, ctx.roles, "report_my_performance")
    return _my_performance(ctx, days, zone_of(ctx.session, ctx.person))


def _my_performance(ctx: InProject, days: int, zone: ZoneInfo) -> MyPerformance:
    """Return the numbers of the person who asks and of their agents, by their time `zone`, their right to it checked."""
    return team_engine.my_performance(ctx.session, ctx.person, ctx.lang, days, utcnow(), zone)


@dataclass(frozen=True)
class ReportPicks:
    """What a report file is narrowed by: the page's filters, and stability's pattern."""
    release_id: int | None = None
    environment_id: int | None = None
    rounds: int = 8
    days: int = 90
    pattern: StabilityPattern | None = None


# The checks a stability file holds: the first 50 under the pattern picked, the cap of the report's other lists.
STABILITY_FILE = 50

# Each report's command, whose right a file of it needs, and its read, by its address's name: the file is built from
# the same read the page sends, and the reports that speak in the person's time zone take the one the file read.
_READS = {
    "quality": ("report_quality",
                lambda ctx, p, _zone: report_quality(ctx, p.release_id, p.environment_id, p.rounds)),
    "flow": ("report_flow", lambda ctx, p, zone: _flow(ctx, p.release_id, p.environment_id, p.days, zone)),
    "stability": ("report_stability",
                  lambda ctx, p, _zone: report_stability(ctx, p.release_id, p.environment_id, pattern=p.pattern,
                                                         limit=STABILITY_FILE)),
    "hot-spots": ("report_hot_spots",
                  lambda ctx, p, _zone: report_hot_spots(ctx, p.release_id, p.environment_id, p.days)),
    "team": ("report_team", lambda ctx, p, _zone: report_team(ctx, p.days)),
    "my-performance": ("report_my_performance", lambda ctx, p, zone: _my_performance(ctx, p.days, zone)),
}
# Each report's filters, as its head draws them (design system § 9.4), in their order on "Summary".
_FILTERS = {
    "quality": ("release", "environment", "rounds"),
    "flow": ("release", "environment", "days"),
    "stability": ("release", "environment", "pattern"),
    "hot-spots": ("release", "environment", "days"),
    "team": ("days",),
    "my-performance": ("days",),
}


def _named(refs, picked: int | None, lang: str) -> str:
    """Return the name of the release or environment picked, or "All" for none."""
    return next((r.name for r in refs if r.id == picked), text("REPORT_PICKED_ALL", lang))


def _picked(choices: ReportChoices | None, report: ReportName, picks: ReportPicks, lang: str) -> list[tuple[str, str | int]]:
    """Return the lines of "Summary" that say the filters picked, each by its name."""
    every = text("REPORT_PICKED_ALL", lang)
    values = {
        "release": lambda: _named(choices.releases, picks.release_id, lang),
        "environment": lambda: _named(choices.environments, picks.environment_id, lang),
        "rounds": lambda: picks.rounds,
        "days": lambda: picks.days,
        "pattern": lambda: text(f"REPORT_PATTERN_{picks.pattern.upper()}", lang) if picks.pattern else every,
    }
    return [(key, values[key]()) for key in _FILTERS[report]]


def report_file(ctx: InProject, report: ReportName, picks: ReportPicks) -> ReportFile:
    """Return one report as an Excel file, with the picks; the report's own command checks its own right."""
    permissions.require(ctx.person, ctx.roles, "report_file")
    command, read = _READS[report]
    permissions.require(ctx.person, ctx.roles, command)  # the report's own right, before anything is read
    zone = zone_of(ctx.session, ctx.person)
    answer = read(ctx, picks, zone)
    picked = _picked(getattr(answer, "choices", None), report, picks, ctx.lang)
    content = file_engine.workbook(report, answer, picked, ctx.lang, zone)
    return ReportFile(name=f"{ctx.slug}-{report}-{utcnow().astimezone(zone).date().isoformat()}.xlsx", content=content)


def round_report(ctx: InProject, round_id: int) -> RoundReport:
    """Return what a round found: its counts, what failed and was blocked, its tickets, what changed and who recorded."""
    permissions.require(ctx.person, ctx.roles, "round_report")
    return reports.round_report(ctx.session, engine.get_round(ctx.session, round_id), ctx.lang)
