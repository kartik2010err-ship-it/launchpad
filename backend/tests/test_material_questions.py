"""Questions about a student's own graphs, bookmarks and pasted passages."""

from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services import material, research_assistant_service
from app.services.ai.anthropic_provider import AnthropicProvider

client = TestClient(app)
PASSWORD = "material-pass-123"

COLUMNS = ["Mesh size (µm)", "Trial", "Fibres caught"]
ROWS = [
    ["50", "1", "120"], ["50", "2", "131"], ["50", "3", "126"],
    ["100", "1", "88"], ["100", "2", "93"], ["100", "3", "90"],
    ["200", "1", "40"], ["200", "2", "44"], ["200", "3", "n/a"],
]
PASSAGE = (
    "Microfibres are a growing share of ocean plastic. We tested three filter meshes on 24 wash loads. "
    "Results show that the 50 µm mesh caught significantly more fibres than the 200 µm mesh (p < 0.01). "
    "Loads were randomised across machines. Finer meshes clogged sooner, which limits their use."
)


def _student() -> tuple[dict, int]:
    email = f"material-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/auth/register",
        json={"name": "Material Tester", "email": email, "password": PASSWORD, "birth_month": 1, "birth_year": 2008},
    )
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post(
        "/projects",
        json={
            "title": "Microfibre filters",
            "initial_question": "Does mesh size change microfibre capture?",
            "grade_level": 10,
            "project_type": "engineering",
            "category": "environmental_science",
        },
        headers=headers,
    )
    assert r.status_code in (200, 201), r.text
    return headers, r.json()["id"]


def _graph(headers: dict, pid: int, rows=ROWS, kind: str = "bar") -> int:
    r = client.post(
        f"/projects/{pid}/graphs",
        json={"title": "Fibres caught by mesh size", "kind": kind, "columns": COLUMNS, "rows": rows,
              "x_column": 0, "y_columns": [2], "source_name": "trials.csv"},
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _conversation(headers: dict, pid: int | None) -> int:
    r = client.post("/assistant/conversations", json={"project_id": pid}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _ask(headers: dict, cid: int, text: str, attachment: dict | None):
    return client.post(
        f"/assistant/conversations/{cid}/messages",
        json={"content": text, "attachment": attachment},
        headers=headers,
    )


# ------------------------------------------------------------- the maths -- #


def _graph_row(rows, kind="bar"):
    return SimpleNamespace(title="T", kind=kind, columns=COLUMNS, rows=rows, x_column=0, y_columns=[2],
                           x_label=None, y_label=None, caption=None)


def test_a_graph_summary_is_worked_out_from_the_rows() -> None:
    s = material.summarize_graph(_graph_row(ROWS))
    [series] = s["series"]
    assert series["n_values"] == 8 and series["skipped"] == 1
    assert [g["x"] for g in series["groups"]] == ["50", "100", "200"]
    assert series["highest"]["x"] == "50" and round(series["highest"]["mean"], 2) == 125.67
    assert series["lowest"] == {"x": "200", "mean": 42.0, "sd": pytest.approx(2.828, abs=1e-3), "n": 2}
    assert series["smallest_group_n"] == 2
    assert series["trend"]["direction"] == "falls" and series["trend"]["r"] < -0.9
    assert s["data_sample_csv"].splitlines()[0] == "Mesh size (µm),Fibres caught"


def test_outliers_use_the_interquartile_range() -> None:
    rows = [["a", "", str(v)] for v in (10, 11, 12, 11, 10, 12, 11, 48)]
    [series] = material.summarize_graph(_graph_row(rows))["series"]
    [o] = series["outliers"]
    assert (o["x"], o["value"]) == ("a", 48.0)
    assert o["others"] == [10, 11, 12, 11, 10, 12]  # the first six of the rest, for the reply
    assert series["trend"] is None  # text x-axis: no straight-line trend


def test_a_group_that_is_simply_different_is_not_an_outlier() -> None:
    rows = [["low", "", str(v)] for v in (10, 11, 12, 11)] + [["high", "", str(v)] for v in (50, 51, 49, 50, 30)]
    [series] = material.summarize_graph(_graph_row(rows))["series"]
    assert [(o["x"], o["value"]) for o in series["outliers"]] == [("high", 30.0)]


def test_a_passage_summary_quotes_findings_and_finds_numbers() -> None:
    s = material.summarize_text(PASSAGE)
    assert s["findings"][0].startswith("Results show that the 50 µm mesh")
    assert s["sample_sizes"] == ["24 wash loads"]
    assert s["statistics"] == ["p < 0.01"]
    assert s["design_words"] == ["randomised"]
    assert material.summarize_text("n = 30 plants were grown.")["sample_sizes"] == ["n = 30"]


def test_numbers_are_shown_to_three_figures() -> None:
    assert [material.fmt(v) for v in (125.6667, 42.0, 0.012345, 1500.4, 0)] == ["126", "42", "0.0123", "1500", "0"]


# ------------------------------------------------- the offline assistant -- #


def test_asking_about_a_graph_answers_from_its_numbers() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid)
    cid = _conversation(headers, pid)
    r = _ask(headers, cid, "What does this show?", {"kind": "graph", "id": gid})
    assert r.status_code == 200, r.text
    reply = r.json()
    assert reply["offline"] is True
    body = reply["content"]
    assert "highest at Mesh size (µm) = 50 (mean 126)" in body
    assert "lowest at Mesh size (µm) = 200 (mean 42)" in body
    assert "tends to fall" in body and "not proof" in body
    assert "**Small samples:**" in body and "as few as 2 readings in a group" in body
    assert "1 cells weren't numbers" in body
    assert "Questions a judge could ask" in body
    # The question remembers what it was about.
    detail = client.get(f"/assistant/conversations/{cid}", headers=headers).json()
    asked = [m for m in detail["messages"] if m["role"] == "user"][-1]
    assert asked["attachment"] == {"kind": "graph", "title": "Fibres caught by mesh size", "id": gid}


def test_asking_about_significance_points_to_a_test() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid)
    r = _ask(headers, _conversation(headers, pid), "Is the difference significant?", {"kind": "graph", "id": gid})
    assert "t-test" in r.json()["content"]
    assert r.json()["guides"][0]["guide_id"] == "choosing-a-statistical-test"


def test_a_pasted_passage_gets_a_reading_guide() -> None:
    headers, pid = _student()
    r = _ask(headers, _conversation(headers, pid), "Help me understand this",
             {"kind": "passage", "title": "Filter study", "text": PASSAGE})
    assert r.status_code == 200, r.text
    body = r.json()["content"]
    assert "- “Results show that the 50 µm mesh caught significantly more fibres" in body
    assert "p < 0.01" in body and "randomised" in body and "24 wash loads" in body
    assert "Does mesh size change microfibre capture?" in body  # tied to their own question


def test_a_comparison_counts_as_design_and_categories_read_naturally() -> None:
    headers, pid = _student()
    passage = ("We tested 60 students reading with and without lyrics. Results show that music with lyrics "
               "reduced comprehension compared to silence (p = 0.03).")
    body = _ask(headers, _conversation(headers, pid), "What did they find?",
                {"kind": "passage", "text": passage}).json()["content"]
    assert "it compares against silence" in body and "60 students" in body
    rows = [["Silence", "", "82"], ["Silence", "", "85"], ["Pop", "", "74"], ["Pop", "", "71"]]
    gid = _graph(headers, pid, rows=rows)
    body = _ask(headers, _conversation(headers, pid), "What does it show?", {"kind": "graph", "id": gid}).json()["content"]
    assert "highest for Silence (mean 83.5)" in body and "Why do you think Silence gave the highest" in body


def test_a_passage_works_without_a_project() -> None:
    headers, _ = _student()
    r = _ask(headers, _conversation(headers, None), "What did they find?", {"kind": "passage", "text": PASSAGE})
    assert r.status_code == 200 and "Reading guide for “Pasted passage”" in r.json()["content"]


def test_a_bookmark_with_no_notes_gets_a_source_check() -> None:
    headers, pid = _student()
    r = client.post(f"/projects/{pid}/bookmarks", json={"url": "https://www.nature.com/articles/x", "title": "Fibre study"}, headers=headers)
    assert r.status_code == 201, r.text
    reply = _ask(headers, _conversation(headers, pid), "Is this any good?", {"kind": "bookmark", "id": r.json()["id"]}).json()
    assert "nature.com" in reply["content"] and "peer-reviewed" in reply["content"]


def test_a_bookmark_with_notes_is_read_like_a_passage() -> None:
    headers, pid = _student()
    r = client.post(f"/projects/{pid}/bookmarks", json={"url": "https://example.org/p", "title": "Notes", "note": PASSAGE}, headers=headers)
    reply = _ask(headers, _conversation(headers, pid), "Summarise", {"kind": "bookmark", "id": r.json()["id"]}).json()
    assert "from your notes" in reply["content"] and "p < 0.01" in reply["content"]


def test_writing_it_for_them_is_still_redirected() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid)
    body = _ask(headers, _conversation(headers, pid), "Write my conclusion for me", {"kind": "graph", "id": gid}).json()["content"]
    assert "What does this show" not in body and "highest at" not in body


# ------------------------------------------------------------ access rules -- #


def test_another_projects_graph_cannot_be_attached() -> None:
    mine, my_pid = _student()
    theirs, their_pid = _student()
    their_graph = _graph(theirs, their_pid)
    r = _ask(mine, _conversation(mine, my_pid), "What does this show?", {"kind": "graph", "id": their_graph})
    assert r.status_code == 404


def test_graphs_need_a_project_and_passages_need_text() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid)
    assert _ask(headers, _conversation(headers, None), "Hi", {"kind": "graph", "id": gid}).status_code == 422
    assert _ask(headers, _conversation(headers, pid), "Hi", {"kind": "passage", "text": "too short"}).status_code == 422
    assert _ask(headers, _conversation(headers, pid), "Hi", {"kind": "passage", "text": "x" * 8001}).status_code == 422


# ---------------------------------------------------------------- real AI -- #


def test_the_ai_gets_the_material_and_the_rules(monkeypatch) -> None:
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        answer = json.dumps({"reply": "Your 50 µm mesh caught the most.", "follow_ups": [], "guide_ids": []})
        return httpx.Response(200, json={"content": [{"type": "text", "text": answer}],
                                         "usage": {"input_tokens": 3000, "output_tokens": 100}})

    settings = get_settings()
    monkeypatch.setattr(settings, "ai_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    provider = AnthropicProvider(client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(research_assistant_service, "get_provider", lambda: provider)

    headers, pid = _student()
    gid = _graph(headers, pid)
    reply = _ask(headers, _conversation(headers, pid), "What does this show?", {"kind": "graph", "id": gid}).json()
    assert reply["offline"] is False and reply["content"] == "Your 50 µm mesh caught the most."
    [body] = sent
    opening = body["messages"][-1]["content"]
    assert opening.startswith("MATERIAL THE STUDENT ATTACHED")
    assert '"highest"' in opening and "50,120" in opening  # computed facts and raw rows
    assert "PROJECT CONTEXT" in opening and opening.rstrip().endswith("What does this show?")
    assert "ATTACHED MATERIAL" in body["system"]
