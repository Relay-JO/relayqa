"""What the reports compute from values alone: a file's columns, times and texts, the months of a year."""
import typing
from datetime import date, datetime, timezone
from typing import get_args
from zoneinfo import ZoneInfo

from app.infrastructure import i18n
from app.reports import commands as commands_reports
from app.reports.shapes import ReportChoices, StabilityCheck, StabilityReport, StabilityStrip, UntakenCheck
from app.reports import report_file, report_team
from tests.workbook import open_workbook, sheet_lines


def _hand_built(untaken_at=None):
    """Return a stability answer made by hand: the writer reads an answer, whatever made it."""
    strip = StabilityStrip(environment="Chrome", cells=["pass", "fail", None, "pass", "fail"])
    return StabilityReport(
        choices=ReportChoices(releases=[], environments=[]), enough=True, closed_rounds=5,
        counts={"swing": 1}, total=1,
        checks=[StabilityCheck(code="USR-001", element="أول", pattern="swing", strips=[strip])],
        upkeep=[], untaken=[UntakenCheck(code="USR-002", element="ثان", last_tested_at=untaken_at)], untaken_total=1)


def test_every_field_of_every_sheet_has_a_column_name_in_both_languages():
    # Proven by mutation: remove REPORT_COLUMN_HEAT and this fails, naming `heat`.
    missing = set()
    for report, sheets in report_file.SHEETS.items():
        answer = typing.get_type_hints(getattr(commands_reports, f"report_{report.replace('-', '_')}"))["return"]
        for field, info in answer.model_fields.items():
            if field == "choices":
                continue
            if field in sheets:
                model = get_args(info.annotation)[0]
                fields = [f for f in model.model_fields if f not in report_file._LEFT_OUT.get(field, report_file._ID)]
                if model is StabilityCheck:
                    fields = report_file._STRIP_COLUMNS
            else:
                fields = [] if field == "counts" else [field]
            missing |= {f for f in fields for lang in i18n.LANGS if f"REPORT_COLUMN_{f.upper()}" not in i18n.TEXTS
                        or not i18n.TEXTS[f"REPORT_COLUMN_{f.upper()}"].get(lang)}
    assert missing == set()


def test_a_time_is_the_readers_with_no_zone():
    # Proven by mutation: `_cell` drops the zone and the cell holds 09:00, the UTC time.
    at = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)
    book = open_workbook(report_file.workbook("stability", _hand_built(at), [], "en", ZoneInfo("Asia/Amman")))
    head, line = sheet_lines(book["No round took it"])
    assert line[head.index("Last result")] == datetime(2026, 11, 1, 12, 0)


def test_a_text_is_never_a_formula():
    # Proven by mutation: `_append` keeps openpyxl's formula type, and the cell is a formula Excel runs.
    answer = _hand_built()
    answer.untaken[0].element = '=HYPERLINK("http://example.invalid","click")'
    book = open_workbook(report_file.workbook("stability", answer, [("release", "=1+1")], "en", ZoneInfo("UTC")))
    cell = book["No round took it"]["B2"]
    assert (cell.value, cell.data_type) == ('=HYPERLINK("http://example.invalid","click")', "s")
    assert book["Summary"]["B1"].data_type == "s"


def test_stabilitys_strips_are_a_line_per_environment_with_five_cells():
    book = open_workbook(report_file.workbook("stability", _hand_built(), [], "en", ZoneInfo("UTC")))
    assert sheet_lines(book["Unstable checks"]) == [
        ["Code", "Detail", "Pattern", "Environment", "4 before", "3 before", "2 before", "Before it", "Latest"],
        ["USR-001", "أول", "Swing", "Chrome", "Pass", "Fail", None, "Pass", "Fail"]]


def test_stabilitys_summary_counts_each_pattern():
    book = open_workbook(report_file.workbook("stability", _hand_built(), [], "en", ZoneInfo("UTC")))
    summary = dict(sheet_lines(book["Summary"]))
    assert (summary["Swing"], summary["Chronic failure"], summary["Unstable checks"]) == (1, 0, 1)


def test_the_months_step_back_over_the_year():
    assert report_team._months(date(2026, 2, 11)) == [date(2025, 11, 1), date(2025, 12, 1), date(2026, 1, 1),
                                                       date(2026, 2, 1)]
