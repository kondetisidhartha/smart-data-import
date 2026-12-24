import io
import zipfile
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.errors import AppError
from app.files import reader
from app.files.reader import read_file


def make_excel(*rows) -> bytes:
    book = Workbook()
    for row in rows:
        book.active.append(row)
    file = io.BytesIO()
    book.save(file)
    return file.getvalue()


def test_finds_the_table_between_titles_gaps_and_totals():
    data = make_excel(
        ["Our clinic"], [], ["ID", "Name", "City", "Start"],
        [1234567.0, " Anna  Weber ", None, datetime(2025, 4, 3)], [], ["Total: 1"],
    )  # fmt: skip
    table = read_file("list.xlsx", data)
    assert table.columns == ["ID", "Name", "City", "Start"]
    assert [row.model_dump() for row in table.rows] == [
        {"number": 4, "cells": ["1234567", "Anna Weber", "", "2025-04-03"]}
    ]
    assert "row 3" in table.notes[0] and "Total: 1" in table.notes[1]


@pytest.mark.parametrize("separator", [",", ";", "\t", "|"])
def test_csv_with_any_separator(separator):
    data = f'Name{separator}City\n"Weber{separator} Anna"{separator}Köln\n'
    for encoding in ("utf-8-sig", "cp1252"):
        table = read_file("list.csv", data.encode(encoding))
        assert table.rows[0].cells[1] == "Köln"
        assert table.rows[0].cells[0].startswith("Weber")


def test_every_column_gets_its_own_name():
    table = read_file("a.csv", b"Name,,Name\nA,B,C\n")
    assert table.columns == ["Name", "Column 2", "Name (2)"]


@pytest.mark.parametrize(
    ("name", "data", "problem"),
    [
        ("a.csv", b"", "empty"),
        ("a.pdf", b"%PDF-1.7", "CSV or Excel"),
        ("a.csv", b"\x00\x01", "CSV or Excel"),
        ("a.xlsx", b"PK broken", "cannot be read"),
        ("a.csv", b"just text\nmore text\n", "no table"),
        ("a.csv", b"Name,City\n", "no rows"),
        ("a.csv", b"Anna,anna@example.com\nBen,ben@example.com\n", "looks like data"),
        ("a.csv", b"a,b\n" + b"1,2\n" * 1001, "too many rows"),
        ("a.csv", ",".join(map(str, range(41))).encode() + b"\n" + b"1," * 41, "too many columns"),
        ("a.csv", b"x" * 2_000_001, "too large"),
    ],
)
def test_files_that_cannot_be_used(name, data, problem):
    with pytest.raises(AppError, match=problem):
        read_file(name, data)


def test_a_file_that_unpacks_to_something_enormous(monkeypatch):
    monkeypatch.setattr(reader, "MAX_UNPACKED_BYTES", 1000)
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("xl/workbook.xml", b"0" * 5000)
    with pytest.raises(AppError, match="too large"):
        read_file("a.xlsx", file.getvalue())
