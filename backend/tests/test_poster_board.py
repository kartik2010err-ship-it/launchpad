"""The poster board arrangement saved with the poster draft."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _student() -> tuple[dict, int]:
    email = f"board-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/auth/register",
        json={"name": "Board Tester", "email": email, "password": "board-pass-123", "birth_month": 1, "birth_year": 2008},
    )
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post(
        "/projects",
        json={"title": "Filters", "initial_question": "Does mesh size change capture?", "grade_level": 10,
              "project_type": "scientific", "category": "environmental_science"},
        headers=headers,
    )
    assert r.status_code in (200, 201), r.text
    return headers, r.json()["id"]


BOARD = {"panels": {"left": ["s:question", "s:background"], "centre": ["s:results", "g:12"], "right": ["s:conclusion"]}}


def test_a_new_poster_has_no_board_until_one_is_saved() -> None:
    headers, pid = _student()
    assert client.get(f"/projects/{pid}/poster", headers=headers).json()["board"] is None


def test_the_board_is_saved_without_touching_the_text() -> None:
    headers, pid = _student()
    client.put(f"/projects/{pid}/poster", json={"sections": {"question": "Does mesh size matter?"}}, headers=headers)
    r = client.put(f"/projects/{pid}/poster", json={"board": BOARD}, headers=headers)
    assert r.status_code == 200, r.text
    body = client.get(f"/projects/{pid}/poster", headers=headers).json()
    assert body["board"] == BOARD
    assert body["sections"]["question"] == "Does mesh size matter?"
    # Saving text later leaves the board where it was.
    client.put(f"/projects/{pid}/poster", json={"sections": {"results": "Finer mesh caught more."}}, headers=headers)
    assert client.get(f"/projects/{pid}/poster", headers=headers).json()["board"] == BOARD


def test_missing_panels_are_filled_in_empty() -> None:
    headers, pid = _student()
    r = client.put(f"/projects/{pid}/poster", json={"board": {"panels": {"centre": ["s:results"]}}}, headers=headers)
    assert r.json()["board"] == {"panels": {"left": [], "centre": ["s:results"], "right": []}}


def test_bad_boards_are_refused() -> None:
    headers, pid = _student()
    for panels in (
        {"left": ["s:question"], "right": ["s:question"]},  # twice
        {"left": ["<script>"]},
        {"middle": ["s:question"]},
        {"left": [f"s:x{i}" for i in range(81)]},
    ):
        r = client.put(f"/projects/{pid}/poster", json={"board": {"panels": panels}}, headers=headers)
        assert r.status_code == 422, panels


def test_another_student_cannot_change_the_board() -> None:
    headers, pid = _student()
    other, _ = _student()
    r = client.put(f"/projects/{pid}/poster", json={"board": BOARD}, headers=other)
    assert r.status_code in (403, 404)
