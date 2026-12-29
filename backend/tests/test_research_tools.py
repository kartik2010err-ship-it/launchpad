"""Notebook tools: the research timer and bookmarks."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.progress import Bookmark, ResearchSession

client = TestClient(app)
PASSWORD = "tools-pass-123"


def _student() -> tuple[dict, int]:
    email = f"tools-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/auth/register",
        json={"name": "Tool Tester", "email": email, "password": PASSWORD, "birth_month": 1, "birth_year": 2008},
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


def _session(headers: dict, pid: int, minutes: float, ago_minutes: float = 0, note: str | None = "Ran trials"):
    end = datetime.now(timezone.utc) - timedelta(minutes=ago_minutes)
    start = end - timedelta(minutes=minutes)
    return client.post(
        f"/projects/{pid}/research-sessions",
        json={"started_at": start.isoformat(), "ended_at": end.isoformat(), "note": note},
        headers=headers,
    )


# ---------------------------------------------------------------- timer -- #


def test_a_timed_session_is_saved_and_totalled() -> None:
    headers, pid = _student()
    r = _session(headers, pid, 25)
    assert r.status_code == 201, r.text
    assert r.json()["minutes"] == 25
    assert _session(headers, pid, 40, ago_minutes=60).status_code == 201
    body = client.get(f"/projects/{pid}/research-sessions", headers=headers).json()
    assert body["minutes_total"] == 65
    now = datetime.now(timezone.utc)
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    expected = sum(
        s["minutes"] for s in body["sessions"] if datetime.fromisoformat(s["started_at"]).replace(tzinfo=timezone.utc) >= monday
    )
    assert body["minutes_this_week"] == expected
    assert [s["minutes"] for s in body["sessions"]] == [25, 40]  # newest first


def test_impossible_sessions_are_refused() -> None:
    headers, pid = _student()
    assert _session(headers, pid, 0.2).status_code == 422  # under a minute
    assert _session(headers, pid, 13 * 60).status_code == 422  # left running
    assert _session(headers, pid, 30, ago_minutes=-60).status_code == 422  # ends in the future
    now = datetime.now(timezone.utc)
    backwards = client.post(
        f"/projects/{pid}/research-sessions",
        json={"started_at": now.isoformat(), "ended_at": (now - timedelta(minutes=5)).isoformat()},
        headers=headers,
    )
    assert backwards.status_code == 422


def test_a_session_can_be_removed() -> None:
    headers, pid = _student()
    sid = _session(headers, pid, 10).json()["id"]
    assert client.delete(f"/projects/{pid}/research-sessions/{sid}", headers=headers).status_code == 204
    assert client.get(f"/projects/{pid}/research-sessions", headers=headers).json()["minutes_total"] == 0


# ------------------------------------------------------------ bookmarks -- #


def _bookmark(headers: dict, pid: int, **fields):
    body = {"url": "https://scholar.google.com/x", "title": "A paper", **fields}
    return client.post(f"/projects/{pid}/bookmarks", json=body, headers=headers)


def test_bookmarks_save_with_tags_and_notes_and_can_be_searched() -> None:
    headers, pid = _student()
    r = _bookmark(headers, pid, title="Microplastics in laundry water", note="Table 2 has mesh sizes",
                  tags=["Microfibres", " #methods ", "microfibres"], url="example.org/paper")
    assert r.status_code == 201, r.text
    saved = r.json()
    assert saved["tags"] == ["microfibres", "methods"]  # cleaned, deduplicated
    assert saved["url"] == "https://example.org/paper"
    _bookmark(headers, pid, title="Filter design basics", tags=["engineering"])

    def titles(**params):
        return [b["title"] for b in client.get(f"/projects/{pid}/bookmarks", params=params, headers=headers).json()]

    assert titles() == ["Filter design basics", "Microplastics in laundry water"]
    assert titles(q="mesh") == ["Microplastics in laundry water"]  # matches the note
    assert titles(q="laundry table") == ["Microplastics in laundry water"]  # every word must match
    assert titles(tag="engineering") == ["Filter design basics"]
    assert titles(q="nothing-like-this") == []


def test_bookmarks_can_be_edited_and_removed() -> None:
    headers, pid = _student()
    bid = _bookmark(headers, pid).json()["id"]
    r = client.patch(f"/projects/{pid}/bookmarks/{bid}", json={"note": "Use fig 3", "tags": ["key"]}, headers=headers)
    assert r.json()["note"] == "Use fig 3" and r.json()["tags"] == ["key"]
    assert client.delete(f"/projects/{pid}/bookmarks/{bid}", headers=headers).status_code == 204
    assert client.get(f"/projects/{pid}/bookmarks", headers=headers).json() == []


def test_bad_bookmarks_are_refused() -> None:
    headers, pid = _student()
    assert _bookmark(headers, pid, url="javascript:alert(1)").status_code == 422
    assert _bookmark(headers, pid, url="not a link").status_code == 422
    assert _bookmark(headers, pid, title="").status_code == 422
    assert _bookmark(headers, pid, tags=[f"t{i}" for i in range(11)]).status_code == 422


def test_another_student_cannot_read_or_change_them() -> None:
    headers, pid = _student()
    bid = _bookmark(headers, pid).json()["id"]
    sid = _session(headers, pid, 10).json()["id"]
    other, _ = _student()
    for path in ("/bookmarks", "/research-sessions"):
        assert client.get(f"/projects/{pid}{path}", headers=other).status_code in (403, 404)
    assert _bookmark(other, pid).status_code in (403, 404)
    assert _session(other, pid, 10).status_code in (403, 404)
    assert client.delete(f"/projects/{pid}/bookmarks/{bid}", headers=other).status_code in (403, 404)
    assert client.delete(f"/projects/{pid}/research-sessions/{sid}", headers=other).status_code in (403, 404)


def test_deleting_the_account_removes_them_with_the_project() -> None:
    headers, pid = _student()
    _bookmark(headers, pid)
    _session(headers, pid, 10)
    r = client.post("/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=headers)
    assert r.status_code == 204, r.text
    with SessionLocal() as db:
        assert db.query(Bookmark).filter(Bookmark.project_id == pid).count() == 0
        assert db.query(ResearchSession).filter(ResearchSession.project_id == pid).count() == 0
