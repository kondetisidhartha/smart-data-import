"""Only the language model is faked."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from app.files.table import Row, Table
from app.main import app
from app.matching.llm import LLM, get_llm


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeModel:
    """Gives the prepared replies and remembers what it was asked. A number is an error."""

    def __init__(self):
        self.replies, self.requests = [], []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.read().decode())
        reply = self.replies.pop(0) if self.replies else 503
        if isinstance(reply, int):
            return httpx.Response(reply, json={"error": {"message": "secret detail"}})
        text = reply if isinstance(reply, str) else json.dumps(reply)
        message = {"role": "assistant", "content": text}
        return httpx.Response(200, json={"choices": [{"index": 0, "message": message}]})


@pytest.fixture
def model():
    return FakeModel()


@pytest.fixture
def llm(model):
    http_client = httpx.AsyncClient(transport=httpx.MockTransport(model))
    client = AsyncOpenAI(
        base_url="http://llm.test/v1", api_key="x", max_retries=0, http_client=http_client
    )
    return LLM(client, ["first", "second"])


@pytest.fixture
def client(llm):
    app.dependency_overrides = {get_llm: lambda: llm}
    yield TestClient(app)
    app.dependency_overrides = {}


@pytest.fixture
def make_table():
    def make(columns: str, *rows: str) -> Table:
        cells = [[cell.strip() for cell in row.split("|")] for row in rows]
        return Table(
            columns=[name.strip() for name in columns.split("|")],
            rows=[Row(number=number, cells=row) for number, row in enumerate(cells, start=2)],
        )

    return make
