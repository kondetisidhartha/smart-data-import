import pytest

from app.matching.columns import mask, match_columns
from app.matching.specialties import suggest_specialties

pytestmark = pytest.mark.anyio
ROW = "12345674 | Weber | 2025-01-31 | 5125550101 | 5125550199"


def targets(result):
    return [(match.target, match.source) for match in result.matches]


async def test_known_and_proven_columns_need_no_ai(make_table, llm, model):
    table = make_table("Whatever | State | Kind", "12345674 | TX | Oncology")
    result = await match_columns(table, llm)
    assert targets(result) == [
        ("provider_id", "values"),
        ("state", "name"),
        ("specialty", "values"),
    ]
    assert not model.requests


async def test_a_known_name_with_other_values_is_not_trusted(make_table, llm, model):
    model.replies = [{"0": "ignore"}]
    result = await match_columns(make_table("State | Email", "active | a@example.com"), llm)
    assert targets(result) == [("ignore", "none"), ("email", "name")]


async def test_the_model_never_sees_values(make_table, llm, model):
    model.replies = [{"1": "last_name", "2": "start_date", "3": "phone", "4": "ignore"}]
    result = await match_columns(make_table("Nr | Fam | Since | Tel | Fax", ROW), llm)
    assert targets(result)[1:] == [
        ("last_name", "ai"), ("start_date", "ai"), ("phone", "ai"), ("ignore", "none"),
    ]  # fmt: skip
    request = model.requests[0]
    assert "Aaaaa" in request and "9999999999" in request
    for value in ("Weber", "12345674", "5125550101", "2025-01-31"):
        assert value not in request


async def test_impossible_suggestions_are_refused(make_table, llm, model):
    model.replies = [{"1": "start_date", "2": "last_name", "3": "phone", "4": "phone"}]
    result = await match_columns(make_table("Nr | Fam | Since | Tel | Fax", ROW), llm)
    # Not a date, not a name, and only one column can be the phone number.
    assert [target for target, _ in targets(result)] == [
        "provider_id", "ignore", "ignore", "phone", "ignore",
    ]  # fmt: skip


@pytest.mark.parametrize("reply", ["no JSON", "[]", {"1": 5}, {"1": "admin"}, {}])
async def test_strange_answers_change_nothing(make_table, llm, model, reply):
    model.replies = [reply, reply]
    result = await match_columns(make_table("State | Fam", "TX | Weber"), llm)
    assert targets(result) == [("state", "name"), ("ignore", "none")]


async def test_the_second_model_helps_when_the_first_one_fails(make_table, llm, model):
    model.replies = [429, {"1": "last_name"}]
    result = await match_columns(make_table("State | Fam", "TX | Weber"), llm)
    assert targets(result)[1] == ("last_name", "ai") and result.is_ai_available


async def test_it_works_without_ai(make_table, llm, model):
    model.replies = [429, 503]
    result = await match_columns(make_table("State | Fam", "TX | Weber"), llm)
    assert targets(result) == [("state", "name"), ("ignore", "none")]
    assert not result.is_ai_available


async def test_specialties(llm, model):
    model.replies = [{"0": "Cardiology", "1": "none"}]
    result = await suggest_specialties(["heart doctor", "dentist", "Pediatrcs"], llm)
    assert [(found.specialty, found.source) for found in result.suggestions] == [
        ("Cardiology", "ai"), (None, "none"), ("Pediatrics", "spelling"),
    ]  # fmt: skip
    assert "Pediatrcs" not in model.requests[0]


async def test_specialties_without_ai(llm):
    result = await suggest_specialties(["heart doctor"], llm)
    assert result.suggestions[0].specialty is None and not result.is_ai_available


def test_mask():
    assert mask("Zoë O'Hara 12") == "Aaa A'Aaaa 99"


async def test_words_for_empty_cells_do_not_count(make_table, llm, model):
    model.replies = [{"1": "end_date"}]
    table = make_table("State | Trm", "TX | n/a", "TX | -", "TX | 2025-01-31", "TX | N/A")
    result = await match_columns(table, llm)
    assert targets(result)[1] == ("end_date", "ai")
