"""Graphs made from uploaded CSV data."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.api.routes.graphs import as_number
from app.db.session import SessionLocal
from app.main import app
from app.models.progress import ProjectGraph

client = TestClient(app)
PASSWORD = "graph-pass-123"

COLUMNS = ["Mesh size (µm)", "Trial", "Fibres caught"]
ROWS = [["50", "1", "120"], ["50", "2", "131"], ["100", "1", "88"], ["100", "2", "93"], ["200", "1", "40"]]


def _student() -> tuple[dict, int]:
    email = f"graphs-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/auth/register",
        json={"name": "Graph Tester", "email": email, "password": PASSWORD, "birth_month": 1, "birth_year": 2008},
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


def _graph(headers: dict, pid: int, **fields):
    body = {"title": "Fibres caught by mesh size", "kind": "bar", "columns": COLUMNS, "rows": ROWS,
            "x_column": 0, "y_columns": [2], "source_name": "trials.csv", **fields}
    return client.post(f"/projects/{pid}/graphs", json=body, headers=headers)


def test_number_rule_matches_what_students_type() -> None:
    assert as_number("12") == 12 and as_number(" -3.5 ") == -3.5 and as_number(".5") == 0.5
    assert as_number("1,234.5") == 1234.5 and as_number("45%") == 45 and as_number("2e3") == 2000
    for text in ("", "n/a", "12 cm", "1,23", "--", "abc", None):
        assert as_number(text) is None


def test_a_graph_is_saved_with_its_data_and_listed() -> None:
    headers, pid = _student()
    r = _graph(headers, pid, caption="  ")
    assert r.status_code == 201, r.text
    g = r.json()
    assert g["rows"] == ROWS and g["columns"] == COLUMNS and g["on_poster"] is False and g["caption"] is None
    listed = client.get(f"/projects/{pid}/graphs", headers=headers).json()
    assert [x["id"] for x in listed] == [g["id"]]


def test_chart_settings_are_checked() -> None:
    headers, pid = _student()
    assert _graph(headers, pid, kind="pie").status_code == 422
    assert _graph(headers, pid, y_columns=[]).status_code == 422
    assert _graph(headers, pid, y_columns=[0]).status_code == 422  # same column on both axes
    assert _graph(headers, pid, y_columns=[7]).status_code == 422
    words = [["a", "low", "1"], ["b", "high", "2"]]
    r = _graph(headers, pid, rows=words, y_columns=[1])
    assert r.status_code == 422 and "no numbers" in r.text
    r = _graph(headers, pid, rows=words, kind="scatter", y_columns=[2])
    assert r.status_code == 422 and "x-axis" in r.text
    assert _graph(headers, pid, rows=[["1", "2"]]).status_code == 422  # ragged row
    assert _graph(headers, pid, rows=[]).status_code == 422
    assert _graph(headers, pid, columns=["only"], rows=[["1"]], y_columns=[0]).status_code == 422
    assert _graph(headers, pid, rows=[["1", "1", "1"]] * 2001).status_code == 422


def test_settings_can_be_changed_and_it_can_go_on_the_poster() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid).json()["id"]
    r = client.patch(f"/projects/{pid}/graphs/{gid}", json={"kind": "scatter", "y_label": "Fibres", "on_poster": True},
                     headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["kind"] == "scatter" and r.json()["on_poster"] is True and r.json()["y_label"] == "Fibres"
    bad = client.patch(f"/projects/{pid}/graphs/{gid}", json={"y_columns": [1, 2, 0]}, headers=headers)
    assert bad.status_code == 422
    assert client.delete(f"/projects/{pid}/graphs/{gid}", headers=headers).status_code == 204
    assert client.get(f"/projects/{pid}/graphs", headers=headers).json() == []


def test_another_student_cannot_read_or_change_them() -> None:
    headers, pid = _student()
    gid = _graph(headers, pid).json()["id"]
    other, _ = _student()
    assert client.get(f"/projects/{pid}/graphs", headers=other).status_code in (403, 404)
    assert _graph(other, pid).status_code in (403, 404)
    assert client.patch(f"/projects/{pid}/graphs/{gid}", json={"on_poster": True}, headers=other).status_code in (403, 404)
    assert client.delete(f"/projects/{pid}/graphs/{gid}", headers=other).status_code in (403, 404)


def test_graphs_are_in_the_data_export_and_go_with_the_account() -> None:
    headers, pid = _student()
    _graph(headers, pid)
    export = client.get("/auth/me/export", headers=headers)
    assert export.status_code == 200 and "Fibres caught by mesh size" in export.text
    r = client.post("/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=headers)
    assert r.status_code == 204, r.text
    with SessionLocal() as db:
        assert db.query(ProjectGraph).filter(ProjectGraph.project_id == pid).count() == 0
