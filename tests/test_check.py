import csv
import io

import pytest
from openpyxl import load_workbook
from pydantic import ValidationError

from app.cleaning.check import Decisions, check_table
from app.cleaning.export import clean_lines, problem_lines, to_csv, to_excel

COLUMNS = "ID | First | Last | Field | State | Start | End"
MATCHES = dict(
    enumerate(
        ["provider_id", "first_name", "last_name", "specialty", "state", "start_date", "end_date"]
    )
)
GOOD = "12345674 | Anna | Weber | Cardiology | TX | 2025-01-31 | "
OTHER = "01234566 | Ben | Okoro | Oncology | CA | 2024-05-01 | "


def check(table, **decisions):
    return check_table(table, Decisions(matches=MATCHES, **decisions))


def test_a_good_row_is_ready(make_table):
    result = check(make_table(COLUMNS, GOOD))
    assert result.counts == {"ready": 1}
    assert not result.missing and not result.changes


def test_missing_values_and_columns(make_table):
    result = check(make_table(COLUMNS, GOOD.replace("Weber", "n/a")))
    assert result.rows[0].values["last_name"].problem == "This is missing."
    result = check_table(make_table(COLUMNS, GOOD), Decisions(matches={0: "provider_id"}))
    assert result.missing == ["first_name", "last_name", "specialty", "state", "start_date"]


def test_only_an_exact_copy_is_removed(make_table):
    copy = GOOD.replace("TX", "Texas")  # Written differently, but the same after cleaning
    result = check(make_table(COLUMNS, GOOD, copy, OTHER))
    assert [row.status for row in result.rows] == ["ready", "duplicate", "ready"]

    table = make_table(COLUMNS, GOOD, GOOD.replace("TX", "OH"))
    result = check(table)
    assert [row.status for row in result.rows] == ["problem", "problem"]
    assert "Row 3" in result.rows[0].values["provider_id"].problem
    result = check(table, left_out={2})
    assert [row.status for row in result.rows] == ["left_out", "ready"]


def test_unclear_dates_are_a_question(make_table):
    table = make_table(COLUMNS, GOOD.replace("2025-01-31", "03/04/2025"))
    result = check(table)
    assert result.dates.is_unclear and result.counts == {"problem": 1}
    result = check(table, date_order="month")
    assert result.rows[0].values["start_date"].after == "2025-03-04"
    assert not result.dates.is_unclear


def test_one_date_can_prove_the_order_of_the_others(make_table):
    first = GOOD.replace("2025-01-31", "03/04/2025")
    result = check(make_table(COLUMNS, first, OTHER.replace("2024-05-01", "23/04/2025")))
    assert result.dates.proof == "23/04/2025"
    assert result.rows[0].values["start_date"].after == "2025-04-03"


def test_the_end_cannot_be_before_the_start(make_table):
    result = check(make_table(COLUMNS, GOOD + "2024-01-01"))
    assert "before the start" in result.rows[0].values["end_date"].problem


def test_a_specialty_is_only_changed_after_approval(make_table):
    table = make_table(COLUMNS, GOOD.replace("Cardiology", "Cardio"))
    result = check(table)
    assert result.unknown_specialties == {"cardio": 1}
    assert result.counts == {"problem": 1}
    result = check(table, specialties={"cardio": "Cardiology"})
    assert result.rows[0].values["specialty"].after == "Cardiology"
    assert result.unknown_specialties == {"cardio": 1}  # Still shown, so it can be changed


def test_what_people_type_is_checked_too(make_table):
    table = make_table(COLUMNS, GOOD.replace("TX", "Bavaria"))
    assert check(table, edits={2: {"state": "Berlin"}}).counts == {"problem": 1}
    assert check(table, edits={2: {"state": "ohio"}}).rows[0].values["state"].after == "OH"


def test_a_full_name_becomes_two_fields(make_table):
    table = make_table("Name", "Weber, Anna", "Ana Maria del Castillo")
    result = check_table(table, Decisions(matches={0: "full_name"}))
    assert result.rows[0].values["first_name"].after == "Anna"
    assert "last name starts" in result.rows[1].values["last_name"].problem
    assert "last_name" not in result.missing


@pytest.mark.parametrize(
    "decisions",
    [
        {"matches": {0: "state", 1: "state"}},
        {"matches": {0: "full_name", 1: "last_name"}},
        {"matches": {0: "password"}},
        {"matches": {}, "specialties": {"x": "Magic"}},
        {"matches": {}, "date_order": "year"},
    ],
)
def test_impossible_decisions(decisions):
    with pytest.raises(ValidationError):
        Decisions(**decisions)


def test_downloads(make_table):
    table = make_table(COLUMNS, OTHER, GOOD.replace("Anna", '=HYPERLINK("http://bad.test")'))
    result = check(table)
    clean = clean_lines(result)
    assert len(clean) == 2 and clean[1][0] == "01234566"
    sheet = load_workbook(io.BytesIO(to_excel(clean))).active
    assert sheet["A2"].value == "01234566"  # Still text, with its zero

    lines = list(csv.reader(io.StringIO(to_csv(problem_lines(table, result)).decode("utf-8-sig"))))
    assert lines[1][0] == "3" and "First name" in lines[1][1]
    assert lines[1][3].startswith("'=")  # Excel does not run this.
