"""Measures the matching of columns and words: uv run python -m evals.run [--save]

With --save, the results are shown on the page.
"""

import asyncio
import json
import sys
import time
from pathlib import Path

from app.config import get_settings
from app.files.table import Row, Table
from app.matching.columns import match_columns
from app.matching.llm import LLM, LLMUnavailableError, get_llm
from app.matching.specialties import suggest_specialties

from .cases import COLUMN_CASES, WORD_CASES, make_table

WAIT_SECONDS, MAX_WAITS = 15, 12  # Free plans only allow a few questions per minute.
RESULTS = Path(__file__).parent.parent / "app" / "static" / "results.json"


class NoLLM:
    """Shows what the code can do alone."""

    models = ["Code only"]

    async def ask(self, *_):
        raise LLMUnavailableError


async def patiently(ask, *arguments, llm):
    """Waits when the limit is reached, because that says nothing about the quality."""
    for _ in range(MAX_WAITS):
        result = await ask(*arguments, llm)
        if result.is_ai_available or isinstance(llm, NoLLM):
            return result
        await asyncio.sleep(WAIT_SECONDS)
    raise SystemExit(f"{llm.models[0]} is not available, so nothing was saved.")


async def measure(llm: LLM | NoLLM) -> dict:
    model, started = llm.models[0], time.monotonic()
    result = {"model": model, "columns": 0, "right": 0, "missed": 0, "wrong": 0}
    for case in COLUMN_CASES:
        names, rows, answers = make_table(case)
        cells = [Row(number=number, cells=row) for number, row in enumerate(rows, start=2)]
        found = await patiently(match_columns, Table(columns=names, rows=cells), llm=llm)
        for name, match, answer in zip(names, found.matches, answers, strict=True):
            result["columns"] += 1
            count(result, match.target, answer, "ignore", f"{case}: {name}")
    words = {"words": len(WORD_CASES), "right": 0, "missed": 0, "wrong": 0}
    found = await patiently(suggest_specialties, list(WORD_CASES), llm=llm)
    for suggestion in found.suggestions:
        count(words, suggestion.specialty, WORD_CASES[suggestion.word], None, suggestion.word)
    print(result, words, f"{time.monotonic() - started:.0f} s", flush=True)
    return result | {"specialties": words}


def count(result: dict, given, right, nothing, what: str) -> None:
    """A wrong match is worse than a missing one, because it is easier to overlook."""
    kind = "right" if given == right else "missed" if given == nothing else "wrong"
    result[kind] += 1
    if kind != "right" and "--quiet" not in sys.argv:
        print(f"  {kind}: {what} -> {given}, not {right}")


async def main() -> None:
    llm = get_llm(get_settings())
    results = [await measure(NoLLM())]
    # Each model has its own limit, so they can be measured at the same time.
    results += await asyncio.gather(*(measure(LLM(llm.client, [model])) for model in llm.models))
    if "--save" in sys.argv:
        RESULTS.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
