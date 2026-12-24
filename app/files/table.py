"""The table that travels between the page and the server. Nothing is stored on the server."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

MAX_ROWS, MAX_COLUMNS, MAX_CELL = 1000, 40, 500

Cell = Annotated[str, StringConstraints(max_length=MAX_CELL)]


class Row(BaseModel):
    number: int  # The row number in the original file, so that people can find it there.
    cells: Annotated[list[Cell], Field(max_length=MAX_COLUMNS)]


class Table(BaseModel):
    columns: Annotated[list[Cell], Field(min_length=1, max_length=MAX_COLUMNS)]
    rows: Annotated[list[Row], Field(min_length=1, max_length=MAX_ROWS)]

    def values(self, column: int) -> list[str]:
        """All filled cells of a column."""
        cells = (row.cells[column] for row in self.rows if column < len(row.cells))
        return [cell for cell in cells if cell]


class ReadFile(Table):
    notes: list[str] = []  # What was left out while reading
