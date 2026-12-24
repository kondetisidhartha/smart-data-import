"""Writes the files for the download."""

import csv
import io

from openpyxl import Workbook

from ..files.table import Table
from .check import Checked
from .fields import FIELDS


def clean_lines(checked: Checked) -> list[list[str]]:
    """Only rows without a problem."""
    lines = [
        [value.after for value in row.values.values()]
        for row in checked.rows
        if row.status == "ready"
    ]
    return [[field.label for field in FIELDS.values()], *lines]


def problem_lines(table: Table, checked: Checked) -> list[list[str]]:
    """The other rows as they were in the file, with the reason."""
    cells = {row.number: row.cells for row in table.rows}
    lines = []
    for row in checked.rows:
        if row.status != "ready":
            reasons = [
                f"{FIELDS[name].label}: {value.problem}"
                for name, value in row.values.items()
                if value.problem
            ]
            reason = row.note or " ".join(reasons)
            lines.append([str(row.number), reason, *map(make_harmless, cells[row.number])])
    return [["Row", "Reason", *map(make_harmless, table.columns)], *lines]


def make_harmless(text: str) -> str:
    """Excel would run a cell like =HYPERLINK(...) as a formula. The quote mark prevents that."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def to_csv(lines: list[list[str]]) -> bytes:
    file = io.StringIO(newline="")
    csv.writer(file).writerows(lines)
    return file.getvalue().encode("utf-8-sig")  # Excel needs the mark to show names like Zoë.


def to_excel(lines: list[list[str]]) -> bytes:
    """All cells are text, so IDs keep their zeros at the start."""
    book = Workbook()
    sheet = book.active
    sheet.title = "Providers"
    for line in lines:
        sheet.append(line)
    sheet.freeze_panes = "A2"
    for column, texts in zip(sheet.columns, zip(*lines, strict=True), strict=True):
        sheet.column_dimensions[column[0].column_letter].width = max(map(len, texts)) + 3
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()
