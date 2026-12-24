import re
from pathlib import Path

import pytest

from app.samples import SAMPLES

STATIC = Path("app/static")


@pytest.mark.parametrize("sample", SAMPLES, ids=lambda sample: sample["file"])
def test_from_the_file_to_the_download(client, model, sample):
    data = (STATIC / "samples" / sample["file"]).read_bytes()
    table = client.post("/api/files", files={"file": (sample["file"], data)}).json()
    known = {
        "clinic-roster.xlsx": {5: "start_date", 6: "end_date", 8: "phone", 10: "new_patients"},
        "partner-export.csv": {1: "full_name", 4: "state", 5: "start_date", 6: "end_date"}
        | {7: "phone", 8: "email"},
    }[sample["file"]]
    model.replies = [{str(column): target for column, target in known.items()}]
    matches = client.post("/api/matches", json=table).json()["matches"]
    decisions = {"matches": {m["column"]: m["target"] for m in matches if m["target"] != "ignore"}}
    request = {"table": table, "decisions": decisions}
    checked = client.post("/api/check", json=request).json()
    assert checked["missing"] == []
    assert checked["counts"]["ready"] >= 10 and checked["counts"]["problem"] >= 3

    clean = client.post("/api/download/csv", json=request).content.decode("utf-8-sig")
    assert len(clean.splitlines()) == checked["counts"]["ready"] + 1
    others = client.post("/api/download/problems", json=request).content.decode("utf-8-sig")
    assert len(others.splitlines()) == len(table["rows"]) - checked["counts"]["ready"] + 1
    assert client.post("/api/download/xlsx", json=request).content.startswith(b"PK")


def test_problems_are_explained(client):
    response = client.post("/api/files", files={"file": ("a.pdf", b"%PDF")})
    assert response.status_code == 400 and "CSV or Excel" in response.json()["detail"]
    assert client.post("/api/check", json={"table": {}}).status_code == 422


def test_the_page(client):
    page = client.get("/")
    assert "default-src 'self'" in page.headers["content-security-policy"]
    for path in re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text):
        assert client.get(path).status_code == 200
    for sample in client.get("/api/setup").json()["samples"]:
        assert client.get(f"/static/samples/{sample['file']}").status_code == 200


def test_the_code_on_the_page_is_the_real_code():
    page = (STATIC / "index.html").read_text()
    blocks = re.findall(r'<pre data-source="([^"]+)"><code>(.*?)</code></pre>', page, re.S)
    assert blocks

    def tidy(text):
        return re.sub(r"\s+", " ", text)

    for source, code in blocks:
        assert tidy(code) in tidy(Path(source).read_text())
