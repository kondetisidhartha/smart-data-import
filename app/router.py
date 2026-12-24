"""The endpoints, in the order in which the page uses them."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from .cleaning.check import Checked, Decisions, check_table
from .cleaning.export import clean_lines, problem_lines, to_csv, to_excel
from .cleaning.fields import FIELDS, TARGETS
from .cleaning.values import SPECIALTIES
from .files.reader import MAX_BYTES, read_file
from .files.table import ReadFile, Table
from .matching.columns import Matches, match_columns
from .matching.llm import LLM, get_llm
from .matching.specialties import Suggestions, Words, suggest_specialties
from .samples import SAMPLES

router = APIRouter(prefix="/api")

EXCEL = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.get("/setup")
async def get_setup() -> dict:
    """What the page needs to know at the start."""
    fields = [
        {"name": field.name, "label": field.label, "is_required": field.is_required}
        for field in FIELDS.values()
    ]
    return {
        "samples": SAMPLES,
        "fields": fields,
        "targets": {
            name: FIELDS[name].label if name in FIELDS else "Full name" for name in TARGETS
        },
        "specialties": SPECIALTIES,
    }


@router.post("/files")
async def read(file: Annotated[UploadFile, File()]) -> ReadFile:
    data = await file.read(MAX_BYTES + 1)
    return await run_in_threadpool(read_file, file.filename or "", data)


@router.post("/matches")
async def match(table: Table, llm: Annotated[LLM, Depends(get_llm)]) -> Matches:
    return await match_columns(table, llm)


@router.post("/specialties")
async def suggest(words: Words, llm: Annotated[LLM, Depends(get_llm)]) -> Suggestions:
    return await suggest_specialties(words.words, llm)


class CheckRequest(BaseModel):
    table: Table
    decisions: Decisions


@router.post("/check")
def check(request: CheckRequest) -> Checked:
    return check_table(request.table, request.decisions)


@router.post("/download/{kind}")
def download(kind: Literal["csv", "xlsx", "problems"], request: CheckRequest) -> Response:
    """Checks everything again, so nothing gets into the file without a check."""
    checked = check_table(request.table, request.decisions)
    if kind == "problems":
        return Response(to_csv(problem_lines(request.table, checked)), media_type="text/csv")
    lines = clean_lines(checked)
    if kind == "csv":
        return Response(to_csv(lines), media_type="text/csv")
    return Response(to_excel(lines), media_type=EXCEL)
