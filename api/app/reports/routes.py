"""The reports' routes, an entry of the REST API: a round's report, the reports and their files."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.reports import commands as commands_reports
from app.deps import Offset, PageSize, ProjectCtx, who
from app.tickets.shapes import StabilityPattern
from app.reports.shapes import (
    FlowReport, HotSpotsReport, MyPerformance, QualityReport, ReportDays, ReportName, ReportRounds, RoundReport,
    StabilityReport, TeamReport,
)

router = APIRouter(prefix="/api/p/{slug}", tags=["project"], dependencies=[Depends(who)])

# An id a filter may leave out: none is "all".
MaybeId = Annotated[int | None, Query(ge=1, le=10**9)]

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/rounds/{round_id}/report", response_model=RoundReport)
def round_report(ctx: ProjectCtx, round_id: int):
    """Read what a round found."""
    return commands_reports.round_report(ctx, round_id)


@router.get("/reports/quality", response_model=QualityReport)
def report_quality(ctx: ProjectCtx, release_id: MaybeId = None, environment_id: MaybeId = None,
                   rounds: ReportRounds = ReportRounds.EIGHT):
    """Read the project and its quality."""
    return commands_reports.report_quality(ctx, release_id, environment_id, int(rounds))


@router.get("/reports/flow", response_model=FlowReport)
def report_flow(ctx: ProjectCtx, release_id: MaybeId = None, environment_id: MaybeId = None,
                days: ReportDays = ReportDays.NINETY):
    """Read the tickets' flow."""
    return commands_reports.report_flow(ctx, release_id, environment_id, int(days))


@router.get("/reports/stability", response_model=StabilityReport)
def report_stability(ctx: ProjectCtx, release_id: MaybeId = None, environment_id: MaybeId = None,
                     pattern: StabilityPattern | None = None, offset: Offset = None, limit: PageSize = None):
    """Read the checks' stability, with a page of the checks under the pattern."""
    return commands_reports.report_stability(ctx, release_id, environment_id, pattern=pattern, offset=offset or 0,
                                             limit=limit or commands_reports.STABILITY_PAGE)


@router.get("/reports/hot-spots", response_model=HotSpotsReport)
def report_hot_spots(ctx: ProjectCtx, release_id: MaybeId = None, environment_id: MaybeId = None,
                     days: ReportDays = ReportDays.NINETY):
    """Read hot spots."""
    return commands_reports.report_hot_spots(ctx, release_id, environment_id, int(days))


@router.get("/reports/team", response_model=TeamReport)
def report_team(ctx: ProjectCtx, days: ReportDays = ReportDays.NINETY):
    """Read the team's numbers."""
    return commands_reports.report_team(ctx, int(days))


@router.get("/reports/my-performance", response_model=MyPerformance)
def report_my_performance(ctx: ProjectCtx, days: ReportDays = ReportDays.NINETY):
    """Read my numbers and my agents'."""
    return commands_reports.report_my_performance(ctx, int(days))


@router.get("/reports/{report}/file", response_class=Response, responses={200: {"content": {XLSX: {}}}})
def report_file(ctx: ProjectCtx, report: ReportName, release_id: MaybeId = None, environment_id: MaybeId = None,
                rounds: ReportRounds = ReportRounds.EIGHT, days: ReportDays = ReportDays.NINETY,
                pattern: StabilityPattern | None = None):
    """Download one report as an Excel file, with the filters picked."""
    file = commands_reports.report_file(ctx, report, commands_reports.ReportPicks(release_id, environment_id, int(rounds),
                                                                                 int(days), pattern))
    return Response(file.content, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{file.name}"'})
