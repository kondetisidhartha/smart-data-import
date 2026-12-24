"""Cleans and checks a whole table with the decisions that the visitor has made."""

from collections import Counter
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from ..files.table import Cell, Table
from .fields import FIELDS, FULL_NAME, TARGETS
from .values import EMPTY, SPECIALTIES, DateOrder, Problem, find_date_order, split_name

DATE_FIELDS = [name for name, field in FIELDS.items() if field.clean is None]


class Decisions(BaseModel):
    """Everything that a person decides. Code and AI only make suggestions."""

    matches: dict[int, str]  # Column of the file -> field of the clean table
    date_order: DateOrder | None = None
    specialties: Annotated[dict[Cell, str], Field(max_length=1000)] = {}
    edits: Annotated[dict[int, dict[str, Cell]], Field(max_length=1000)] = {}
    left_out: Annotated[set[int], Field(max_length=1000)] = set()  # Row numbers

    @model_validator(mode="after")
    def check(self):
        targets = list(self.matches.values())
        if unknown := set(targets) - set(TARGETS):
            raise ValueError(f"Unknown field: {', '.join(sorted(unknown))}")
        if len(set(targets)) < len(targets):
            raise ValueError("A field can only be used for one column.")
        if FULL_NAME in targets and {"first_name", "last_name"} & set(targets):
            raise ValueError("Use the full name, or the first and last name, but not both.")
        if set(self.specialties.values()) - set(SPECIALTIES):
            raise ValueError("This specialty is not on the list.")
        return self


class Value(BaseModel):
    before: str = ""
    after: str = ""
    problem: str = ""


class CheckedRow(BaseModel):
    number: int
    status: Literal["ready", "problem", "duplicate", "left_out"]
    note: str = ""
    values: dict[str, Value]


class Dates(BaseModel):
    order: DateOrder | None
    proof: str  # A date from the file that only works this way
    is_unclear: bool


class Checked(BaseModel):
    rows: list[CheckedRow]
    missing: list[str]  # Required fields without a column
    dates: Dates
    unknown_specialties: dict[str, int]  # Words that are not on the list, and how often
    counts: dict[str, int]
    changes: dict[str, int]  # How many values were rewritten in each field


def check_table(table: Table, decisions: Decisions) -> Checked:
    columns = {target: column for column, target in decisions.matches.items()}
    raw = {row.number: read_row(row.cells, columns, decisions, row.number) for row in table.rows}

    date_texts = [row[name].before for row in raw.values() for name in DATE_FIELDS]
    found_order, proof = find_date_order(date_texts)
    order = decisions.date_order or found_order

    chosen = {word.lower(): specialty for word, specialty in decisions.specialties.items()}
    unknown: Counter[str] = Counter()
    rows, is_unclear = [], False
    for number, values in raw.items():
        for name, value in values.items():
            if not value.problem:
                clean_value(name, value, order, chosen)
            if name == "specialty" and value.before and value.before.lower() in chosen:
                unknown[value.before.lower()] += 1
            elif name == "specialty" and value.problem and value.before:
                unknown[value.before.lower()] += 1
            if name in DATE_FIELDS and not order and "Which number" in value.problem:
                is_unclear = True
        check_period(values)
        rows.append(CheckedRow(number=number, status="ready", values=values))

    mark_rows(rows, decisions.left_out)
    given = set(columns) | ({"first_name", "last_name"} if FULL_NAME in columns else set())
    return Checked(
        rows=rows,
        missing=[name for name, field in FIELDS.items() if field.is_required and name not in given],
        dates=Dates(order=order, proof=proof, is_unclear=is_unclear),
        unknown_specialties=dict(unknown.most_common()),
        counts=Counter(row.status for row in rows),
        changes=Counter(
            name
            for row in rows
            for name, value in row.values.items()
            if value.before and not value.problem and value.before != value.after
        ),
    )


def read_row(
    cells: list[str], columns: dict[str, int], decisions: Decisions, number: int
) -> dict[str, Value]:
    """Collects the original texts of a row. What the visitor has typed replaces them."""
    texts = {name: cells[column] if column < len(cells) else "" for name, column in columns.items()}
    values = {name: Value(before=texts.get(name, "").strip()) for name in FIELDS}
    if texts.get(FULL_NAME):
        try:
            first, last = split_name(texts[FULL_NAME])
            values |= {"first_name": Value(before=first), "last_name": Value(before=last)}
        except Problem as problem:
            values |= {
                name: Value(before=texts[FULL_NAME], problem=str(problem))
                for name in ("first_name", "last_name")
            }
    for name, text in decisions.edits.get(number, {}).items():
        if name in values:
            values[name] = Value(before=text.strip())
    return values


def clean_value(name: str, value: Value, order: DateOrder | None, chosen: dict[str, str]) -> None:
    field = FIELDS[name]
    if value.before.lower() in EMPTY:
        if field.is_required:
            value.problem = "This is missing."
        return
    try:
        if name == "specialty" and value.before.lower() in chosen:
            value.after = chosen[value.before.lower()]
        else:
            value.after = field.apply(value.before, order)
    except Problem as problem:
        value.problem = str(problem)


def check_period(values: dict[str, Value]) -> None:
    start, end = values["start_date"].after, values["end_date"].after
    if start and end and end < start:
        values["end_date"].problem = "The end is before the start."


def mark_rows(rows: list[CheckedRow], left_out: set[int]) -> None:
    """Finds problems and duplicates. Only an exact copy is removed without asking."""
    first_with_id: dict[str, CheckedRow] = {}
    for row in rows:
        if row.number in left_out:
            row.status, row.note = "left_out", "You left this row out."
            continue
        provider_id = row.values["provider_id"]
        first = first_with_id.setdefault(provider_id.after, row) if provider_id.after else row
        if first is not row:
            if content(first) == content(row):
                row.status, row.note = "duplicate", f"Exact copy of row {first.number}."
                continue
            # Nobody but a person can know which of the two rows is right.
            provider_id.problem = f"Row {first.number} has the same ID, but other values."
            first.values[
                "provider_id"
            ].problem = f"Row {row.number} has the same ID, but other values."
    for row in rows:
        if row.status == "ready" and any(value.problem for value in row.values.values()):
            row.status = "problem"


def content(row: CheckedRow) -> list[str]:
    return [value.after or value.before for value in row.values.values()]
