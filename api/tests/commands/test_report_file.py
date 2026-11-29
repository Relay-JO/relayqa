"""A report as an Excel file, read through the command."""
import pytest

from app.infrastructure import i18n
from app.reports import commands as commands_reports
from app.reports import report_file
from tests.build import PEOPLE, SECTION_TITLE
from tests.commands.conftest import refused
from tests.workbook import open_workbook, sheet_lines


@pytest.fixture
def file_section(build):
    return build.section(SECTION_TITLE, "USR", checks=("أول", "ثان"))


def _round(build, results):
    """Start a round, record its results, close it; return its id."""
    round_id = build.round().id
    for code, result in results:
        build.result(round_id, code, result, severity="major" if result == "fail" else None)
    build.close(round_id)
    return round_id


def _file(world, report, who="owner", lang="en", **picks):
    with world(who, lang=lang) as ctx:
        made = commands_reports.report_file(ctx, report, commands_reports.ReportPicks(**picks))
    return made, open_workbook(made.content)


@pytest.mark.parametrize(("report", "sheets"), list(report_file.SHEETS.items()), ids=list(report_file.SHEETS))
def test_every_report_downloads_with_its_sheets_in_order(world, report, sheets):
    _, book = _file(world, report)
    assert book.sheetnames == ["Summary"] + [i18n.text(f"REPORT_SHEET_{s.upper()}", "en") for s in sheets]


def test_the_numbers_are_the_pages(build, world, file_section):
    _round(build, [("USR-001", "pass"), ("USR-002", "fail")])
    _round(build, [("USR-001", "fail"), ("USR-002", "pass")])
    with world("owner") as ctx:
        page = commands_reports.report_quality(ctx, None, None, 8)
    _, book = _file(world, "quality")
    head, *lines = sheet_lines(book["Rounds"])
    columns = [f for f in type(page.rounds[0]).model_fields if f != "id"]
    assert head == [report_file.column_name(c, "en") for c in columns]
    assert lines == [[getattr(r, c) for c in columns] for r in page.rounds]


@pytest.mark.parametrize(("lang", "status", "severity"), [("en", "New", "Major"),
                                                          ("ar", "جديدة", i18n.label("severities", "major", "ar"))])
def test_a_code_is_written_as_its_name(build, world, file_section, lang, status, severity):
    build.ticket(node=file_section.id)
    _, book = _file(world, "flow", lang=lang)
    head, line = sheet_lines(book.worksheets[-1])
    assert line[head.index(report_file.column_name("status", lang))] == status
    assert line[head.index(report_file.column_name("severity", lang))] == severity


def test_an_arabic_file_reads_right_to_left(world):
    # Proven by mutation: `_fill` forgets `rightToLeft` and the tables' sheets read left to right.
    _, book = _file(world, "flow", lang="ar")
    assert [bool(sheet.sheet_view.rightToLeft) for sheet in book.worksheets] == [True] * len(book.worksheets)
    # the twin: an English file reads left to right
    _, book = _file(world, "flow", lang="en")
    assert [bool(sheet.sheet_view.rightToLeft) for sheet in book.worksheets] == [False] * len(book.worksheets)


def test_the_members_sheet_writes_no_raw_code(world):
    # Proven by mutation: `_LEFT_OUT` loses "kind" and the sheet holds `agent` and `human`.
    _, book = _file(world, "team")
    head, *rest = sheet_lines(book["Members"])
    assert {cell for line in rest for cell in line} & {"agent", "human"} == set()
    owner, dev, agent = (name for _key, name, _roles in PEOPLE)
    assert {(line[head.index("Name")], line[head.index("Agent of")]) for line in rest} == {
        (owner, None), (dev, None), (i18n.text("AGENT_NAME", "en", name=agent, owner=owner), owner)}


def test_the_summary_names_the_filters_picked(build, world):
    release = build.release("2.4")
    _, book = _file(world, "quality", release_id=release, rounds=16)
    summary = dict(sheet_lines(book["Summary"]))
    assert (summary["Release"], summary["Environment"], summary["Last rounds"]) == ("2.4", "All", 16)
    _, book = _file(world, "stability", pattern="swing", lang="ar")
    assert dict(sheet_lines(book["الخلاصة"]))["النمط"] == "تذبذب"


def test_a_member_cannot_download_the_team(world):
    # Proven by mutation: `_READS["team"]` calls `report_my_performance` and the member downloads it.
    assert refused(_file, world, "team", who="dev").code == "PERMISSION_DENIED"
    # the twin: their own numbers download
    _, book = _file(world, "my-performance", who="dev")
    assert book.sheetnames == ["Summary", "Members", "Fixes each month"]
