"""A report as an Excel file: built from the report's own answer, so its numbers are the page's. Nothing is written."""
from datetime import datetime, tzinfo
from io import BytesIO
from typing import get_args

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from pydantic import BaseModel

from app.infrastructure.i18n import label, text
from app.tickets.shapes import StabilityPattern

# Each report's fields that are sheets, in the page's order; every other field but `choices` is a Summary line.
SHEETS: dict[str, tuple[str, ...]] = {
    "quality": ("rounds", "regressions", "found_after_release"),
    "flow": ("weeks", "statuses", "severities", "oldest"),
    "stability": ("checks", "upkeep", "untaken"),
    "hot-spots": ("sections",),
    "team": ("cards",),
    "my-performance": ("cards", "months"),
}
# The fields whose values are a lookup's code, by the lookup table that names them; a strip's cells are results.
_CODED = {"kind": "ticket_kinds", "status": "ticket_statuses", "severity": "severities", "reason": "change_reasons",
          "result": "result_values"}
# The fields no sheet writes, by sheet: a row's id, and the members' kind, a person's and not a ticket's.
_LEFT_OUT: dict[str, set[str]] = {"cards": {"id", "kind"}}
_ID = {"id"}
# The columns of stability's strips: a line per check and environment, its 5 cells oldest first, as the page draws them.
_STRIP_COLUMNS = ["code", "element", "pattern", "environment", "cell_4", "cell_3", "cell_2", "cell_1", "cell_0"]
# The widest a column is drawn, in characters: a long title wraps no further than this.
_WIDEST = 60


def column_name(field: str, lang: str) -> str:
    """Return a column's or a Summary line's name in a language."""
    return text(f"REPORT_COLUMN_{field.upper()}", lang)


def _cell(field: str, value, lang: str, zone: tzinfo):
    """Return the value as a cell holds it: a code as its name, a time in the reader's zone with no zone, True as Yes."""
    if value is None:
        return None
    if isinstance(value, bool):
        return text("REPORT_YES", lang) if value else None
    if isinstance(value, datetime):
        return value.astimezone(zone).replace(tzinfo=None)
    if field == "roles":
        return " · ".join(label("roles", code, lang) for code in value)
    if field == "pattern":
        return text(f"REPORT_PATTERN_{value.upper()}", lang)
    if field in _CODED:
        return label(_CODED[field], value, lang)
    return value


def _strips(rows: list[BaseModel]) -> list[dict]:
    """Return stability's checks as a line per check and environment, the five cells as five columns."""
    lines = []
    for row in rows:
        for strip in row.strips:
            line = {"code": row.code, "element": row.element, "pattern": row.pattern, "environment": strip.environment}
            line.update({f"cell_{4 - i}": cell for i, cell in enumerate(strip.cells)})
            lines.append(line)
    return lines


def _rows(report: str, sheet: str, rows: list[BaseModel], model: type[BaseModel]) -> tuple[list[str], list[dict]]:
    """Return a sheet's columns and its lines: the rows' fields in their order, with no id."""
    if report == "stability" and sheet == "checks":
        return _STRIP_COLUMNS, _strips(rows)
    out = _LEFT_OUT.get(sheet, _ID)
    return [f for f in model.model_fields if f not in out], [row.model_dump(exclude=out) for row in rows]


def _append(ws: Worksheet, values: list) -> None:
    """Append a line; a text that starts with "=" stays text, never a formula Excel runs: members write the titles."""
    ws.append(values)
    for cell in ws[ws.max_row]:
        if cell.data_type == "f":
            cell.data_type = "s"


def _fill(ws: Worksheet, columns: list[str], lines: list[dict], lang: str, zone: tzinfo) -> None:
    """Write the head, bold and frozen, the lines, and each column as wide as its text."""
    ws.append([column_name(c, lang) for c in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    ws.freeze_panes = "A2"
    for line in lines:
        _append(ws, [_cell("result" if c.startswith("cell_") else c, line.get(c), lang, zone) for c in columns])
    for column in ws.columns:
        widest = max((len(str(cell.value)) for cell in column if cell.value is not None), default=8)
        ws.column_dimensions[column[0].column_letter].width = min(_WIDEST, widest + 2)
    ws.sheet_view.rightToLeft = lang == "ar"


def _summary(ws: Worksheet, report: str, answer: BaseModel, picked: list[tuple[str, str | int]], lang: str,
             zone: tzinfo) -> None:
    """Write what was picked, then each single number; stability's counts a line per pattern, gravest first."""
    for key, value in picked:
        _append(ws, [text(f"REPORT_PICKED_{key.upper()}", lang), value])
    for field, value in answer:
        if field == "choices" or field in SHEETS[report]:
            continue
        if field == "counts":
            for pattern in get_args(StabilityPattern):
                ws.append([text(f"REPORT_PATTERN_{pattern.upper()}", lang), value.get(pattern, 0)])
        else:
            _append(ws, [column_name(field, lang), _cell(field, value, lang, zone)])
    ws.column_dimensions["A"].width = max((len(str(c.value)) for c in ws["A"] if c.value), default=8) + 2
    ws.sheet_view.rightToLeft = lang == "ar"


def workbook(report: str, answer: BaseModel, picked: list[tuple[str, str | int]], lang: str, zone: tzinfo) -> bytes:
    """Return the report's file: "Summary" with what was picked and the single numbers, then a sheet for each table."""
    book = Workbook()
    summary = book.active
    summary.title = text("REPORT_SHEET_SUMMARY", lang)
    _summary(summary, report, answer, picked, lang, zone)
    for sheet in SHEETS[report]:
        model = get_args(type(answer).model_fields[sheet].annotation)[0]
        columns, lines = _rows(report, sheet, getattr(answer, sheet), model)
        _fill(book.create_sheet(text(f"REPORT_SHEET_{sheet.upper()}", lang)), columns, lines, lang, zone)
    out = BytesIO()
    book.save(out)
    return out.getvalue()
