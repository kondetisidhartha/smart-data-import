"""Reads CSV and Excel files that people made for people: with titles, gaps and totals."""

import csv
import io
import zipfile
from datetime import datetime, time

from openpyxl import load_workbook

from ..cleaning.values import Problem, clean_email, clean_id, clean_phone, read_date
from ..errors import AppError
from .table import MAX_CELL, MAX_COLUMNS, MAX_ROWS, ReadFile, Row

MAX_BYTES = 2_000_000
MAX_UNPACKED_BYTES = 30_000_000  # A small Excel file can unpack to something enormous.
HEADER_SEARCH_ROWS = 15


def read_file(name: str, data: bytes) -> ReadFile:
    if not data:
        raise AppError("This file is empty.")
    if len(data) > MAX_BYTES:
        raise AppError("This file is too large. The limit is 2 MB.")
    if data.startswith(b"PK"):
        lines = read_excel(data)
    elif name.lower().endswith((".csv", ".txt", ".tsv")) and b"\x00" not in data:
        lines = read_csv(data)
    else:
        raise AppError("Please choose a CSV or Excel (.xlsx) file.")
    return find_table(lines)


def read_csv(data: bytes) -> list[list[str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")  # Older versions of Excel save this.
    start = text.splitlines()[:HEADER_SEARCH_ROWS]
    separator = max(",;\t|", key=lambda mark: sum(line.count(mark) for line in start))
    try:
        return list(csv.reader(io.StringIO(text, newline=""), delimiter=separator))
    except csv.Error as problem:
        raise AppError("This CSV file cannot be read.") from problem


def read_excel(data: bytes) -> list[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as package:
            if sum(part.file_size for part in package.infolist()) > MAX_UNPACKED_BYTES:
                raise AppError("This Excel file is too large.")
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = book.worksheets[0]
        # Sheets often claim to have a million rows, so the number that is read is limited here.
        limit = MAX_ROWS + HEADER_SEARCH_ROWS + 1
        cells = sheet.iter_rows(max_row=limit, max_col=MAX_COLUMNS + 1, values_only=True)
        return [[to_text(cell) for cell in row] for row in cells]
    except AppError:
        raise
    except Exception as problem:  # A broken file can fail in many ways inside the library.
        raise AppError("This Excel file cannot be read.") from problem


def to_text(cell: object) -> str:
    if cell is None:
        return ""
    if isinstance(cell, datetime):
        return cell.date().isoformat() if cell.time() == time() else cell.isoformat(" ")
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return str(cell)


def find_table(lines: list[list[str]]) -> ReadFile:
    lines = [[" ".join(cell.split())[:MAX_CELL] for cell in line] for line in lines]
    filled = [sum(map(bool, line)) for line in lines]
    widest = max(filled, default=0)
    if widest < 2:
        raise AppError("There is no table with at least two columns in this file.")

    # The header is the first row that is almost as wide as the table. Titles are shorter.
    header = next(index for index, count in enumerate(filled) if count >= max(2, widest * 0.6))
    if header >= HEADER_SEARCH_ROWS:
        raise AppError(f"There are no column names in the first {HEADER_SEARCH_ROWS} rows.")

    if any(map(is_data, lines[header])):
        # Also protects people: the names of the columns are sent to the AI.
        raise AppError("The first row looks like data. Please add a row with column names.")

    width = max(index + 1 for line in lines[header:] for index, cell in enumerate(line) if cell)
    if width > MAX_COLUMNS:
        raise AppError(f"This table has too many columns. The limit is {MAX_COLUMNS}.")

    rows, left_out = [], []
    for number, line in enumerate(lines[header + 1 :], start=header + 2):
        cells = (line + [""] * width)[:width]
        count = sum(map(bool, cells))
        if count == 1 and widest > 3:
            left_out.append(f"{number} (“{next(filter(None, cells))[:40]}”)")
        elif count:
            rows.append(Row(number=number, cells=cells))
    if not rows:
        raise AppError("There are column names in this file, but no rows below them.")
    if len(rows) > MAX_ROWS:
        raise AppError(f"This table has too many rows. The limit is {MAX_ROWS}.")

    notes = []
    if header:
        notes.append(f"The column names are in row {header + 1}. The rows above are not used.")
    if left_out:
        notes.append(f"Not used, because only one cell is filled: row {', '.join(left_out[:5])}.")
    return ReadFile(columns=name_columns(lines[header], width), rows=rows, notes=notes)


def is_data(cell: str) -> bool:
    for clean in (clean_email, clean_phone, clean_id, lambda text: read_date(text, "day")):
        try:
            return bool(clean(cell))
        except Problem:
            continue
    return False


def name_columns(header: list[str], width: int) -> list[str]:
    """Every column needs a name of its own."""
    names: list[str] = []
    for index in range(width):
        name = (header[index] if index < len(header) else "") or f"Column {index + 1}"
        copies = sum(other == name or other.startswith(f"{name} (") for other in names)
        names.append(f"{name} ({copies + 1})" if copies else name)
    return names
