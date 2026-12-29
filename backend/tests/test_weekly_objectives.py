"""Weekly objectives: a student's own goals for a week, shown on This Week and the calendar."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.progress import WeeklyObjective

client = TestClient(app)
PASSWORD = "objective-pass"


def _student() -> tuple[dict, int]:
    email = f"obj-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/auth/register",
        json={"name": "Obj Tester", "email": email, "password": PASSWORD, "birth_month": 1, "birth_year": 2008},
    )
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post(
        "/projects",
        json={
            "title": "Seed germination",
            "initial_question": "Do seeds sprout faster when warm?",
            "grade_level": 9,
            "project_type": "scientific",
            "category": "environmental_science",
        },
        headers=headers,
    )
    assert r.status_code in (200, 201), r.text
    return headers, r.json()["id"]


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _add(headers: dict, pid: int, text: str, week: date | None = None):
    week = week or date.today()
    return client.post(f"/projects/{pid}/objectives", json={"week_start": week.isoformat(), "text": text}, headers=headers)


def test_add_tick_and_list_an_objective_for_this_week() -> None:
    headers, pid = _student()
    wednesday = _monday(date.today()) + timedelta(days=2)
    r = _add(headers, pid, " Order seeds ", wednesday)
    assert r.status_code == 201, r.text
    objective = r.json()
    assert objective["week_start"] == _monday(date.today()).isoformat()  # stored against the Monday
    assert objective["text"] == "Order seeds"
    assert objective["done_at"] is None

    r = client.patch(f"/projects/{pid}/objectives/{objective['id']}", json={"done": True}, headers=headers)
    assert r.json()["done_at"] is not None
    listed = client.get(f"/projects/{pid}/objectives", headers=headers).json()
    assert [o["text"] for o in listed] == ["Order seeds"]

    r = client.patch(f"/projects/{pid}/objectives/{objective['id']}", json={"done": False}, headers=headers)
    assert r.json()["done_at"] is None


def test_weeks_are_kept_apart_and_the_calendar_range_returns_both() -> None:
    headers, pid = _student()
    this_week = _monday(date.today())
    next_week = this_week + timedelta(days=7)
    _add(headers, pid, "Now", this_week)
    _add(headers, pid, "Later", next_week)
    assert [o["text"] for o in client.get(f"/projects/{pid}/objectives", headers=headers).json()] == ["Now"]
    nxt = client.get(f"/projects/{pid}/objectives", params={"week": next_week.isoformat()}, headers=headers).json()
    assert [o["text"] for o in nxt] == ["Later"]
    both = client.get(
        f"/projects/{pid}/objectives",
        params={"start": this_week.isoformat(), "end": (next_week + timedelta(days=6)).isoformat()},
        headers=headers,
    ).json()
    assert [o["text"] for o in both] == ["Now", "Later"]
    too_wide = client.get(
        f"/projects/{pid}/objectives",
        params={"start": this_week.isoformat(), "end": (this_week + timedelta(days=200)).isoformat()},
        headers=headers,
    )
    assert too_wide.status_code == 422


def test_delete_and_validation() -> None:
    headers, pid = _student()
    assert _add(headers, pid, "").status_code == 422
    assert _add(headers, pid, "x" * 301).status_code == 422
    oid = _add(headers, pid, "Temp").json()["id"]
    assert client.delete(f"/projects/{pid}/objectives/{oid}", headers=headers).status_code == 204
    assert client.get(f"/projects/{pid}/objectives", headers=headers).json() == []
    assert client.patch(f"/projects/{pid}/objectives/{oid}", json={"done": True}, headers=headers).status_code == 404


def test_a_week_holds_at_most_20() -> None:
    headers, pid = _student()
    for i in range(20):
        assert _add(headers, pid, f"Goal {i}").status_code == 201
    assert _add(headers, pid, "One too many").status_code == 422


def test_another_student_cannot_read_or_change_them() -> None:
    headers, pid = _student()
    oid = _add(headers, pid, "Mine").json()["id"]
    other, _ = _student()
    assert client.get(f"/projects/{pid}/objectives", headers=other).status_code in (403, 404)
    assert _add(other, pid, "Sneaky").status_code in (403, 404)
    assert client.patch(f"/projects/{pid}/objectives/{oid}", json={"done": True}, headers=other).status_code in (403, 404)
    assert client.delete(f"/projects/{pid}/objectives/{oid}", headers=other).status_code in (403, 404)


def test_deleting_the_account_removes_its_objectives() -> None:
    headers, pid = _student()
    _add(headers, pid, "Gone soon")
    r = client.post("/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=headers)
    assert r.status_code == 204, r.text
    with SessionLocal() as db:
        assert db.query(WeeklyObjective).filter(WeeklyObjective.project_id == pid).count() == 0
