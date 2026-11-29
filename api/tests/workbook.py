"""Read a report's Excel file as a person opens it: its sheets and their lines."""
from io import BytesIO

from openpyxl import load_workbook
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet


def open_workbook(content: bytes) -> Workbook:
    """Open the file's bytes as a workbook."""
    return load_workbook(BytesIO(content))


def sheet_lines(sheet: Worksheet) -> list[list]:
    """Return the sheet's lines, each a list of its cells' values."""
    return [list(row) for row in sheet.iter_rows(values_only=True)]
