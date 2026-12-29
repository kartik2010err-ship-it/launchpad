"""Moving a project from a student's personal workspace into a club they joined later."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "move-pass-1234"


def _register(name: str) -> tuple[dict, int]:
    email = f"move-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/auth/register", json={"name": name, "email": email, "password": PASSWORD,
                                            "birth_month": 1, "birth_year": 2008})
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    me = client.get("/auth/me", headers=headers).json()
    return headers, me["id"]


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


@pytest.fixture()
def world() -> dict:
    """A student with a well-used personal project, and a club with every role in it."""
    student, student_id = _register("Sam Student")
    owner, _ = _register("Olivia Owner")
    lead, lead_id = _register("Leo Lead")
    mentor, mentor_id = _register("Mia Mentor")
    member, _ = _register("Max Member")
    outsider, _ = _register("Oscar Outsider")

    r = client.post("/workspaces", json={"name": f"Hamilton Club {uuid.uuid4().hex[:4]}",
                                         "default_project_visibility": "workspace"}, headers=owner)
    assert r.status_code == 201, r.text
    club = r.json()
    for headers in (student, lead, mentor, member):
        assert client.post("/workspaces/join", json={"join_code": club["join_code"]}, headers=headers).status_code == 200
    for uid, role in ((lead_id, "lead"), (mentor_id, "mentor")):
        assert client.patch(f"/workspaces/{club['id']}/members/{uid}", json={"role": role}, headers=owner).status_code == 200

    r = client.post("/projects", json={"title": "Music and studying", "initial_question": "Does music affect focus?",
                                       "grade_level": 10, "project_type": "scientific",
                                       "category": "behavioral_social_science"}, headers=student)
    assert r.status_code in (200, 201), r.text
    project = r.json()
    pid = project["id"]
    personal = next(w for w in client.get("/workspaces", headers=student).json() if w["is_personal"])
    assert project["workspace_id"] == personal["id"]

    # Fill it with everything a student builds up.
    assert client.post(f"/projects/{pid}/notebook", json={"entry_date": date.today().isoformat(),
                                                          "what_was_done": "Ran 3 trials in silence"}, headers=student).status_code == 201
    now = datetime.now(timezone.utc)
    assert client.post(f"/projects/{pid}/research-sessions", json={"started_at": (now - timedelta(minutes=40)).isoformat(),
                                                                   "ended_at": now.isoformat(), "note": "Trials"}, headers=student).status_code == 201
    assert client.post(f"/projects/{pid}/bookmarks", json={"url": "https://example.org/lyrics", "title": "Lyrics study",
                                                           "tags": ["music"]}, headers=student).status_code == 201
    assert client.post(f"/projects/{pid}/graphs", json={"title": "Scores", "kind": "bar", "columns": ["Music", "Score"],
                                                        "rows": [["Silence", "82"], ["Pop", "74"]], "x_column": 0,
                                                        "y_columns": [1], "source_name": None}, headers=student).status_code == 201
    assert client.put(f"/projects/{pid}/poster", json={"sections": {"hypothesis": "Silence beats pop."}}, headers=student).status_code == 200
    assert client.post(f"/projects/{pid}/milestones/background_research/complete", json={"note": "Read 5 papers"}, headers=student).status_code == 200
    assert client.post(f"/projects/{pid}/objectives", json={"week_start": _monday(date.today()).isoformat(),
                                                            "text": "Run pop trials"}, headers=student).status_code == 201
    return {"student": student, "owner": owner, "lead": lead, "mentor": mentor, "member": member, "outsider": outsider,
            "club": club, "personal": personal, "pid": pid}


def _snapshot(headers: dict, pid: int) -> dict:
    get = lambda path: client.get(f"/projects/{pid}{path}", headers=headers).json()  # noqa: E731
    return {
        "notebook": [e["what_was_done"] for e in get("/notebook")],
        "sessions": get("/research-sessions")["minutes_total"],
        "bookmarks": [b["title"] for b in get("/bookmarks")],
        "graphs": [g["title"] for g in get("/graphs")],
        "poster": get("/poster")["sections"],
        "milestones": [m["key"] for m in get("/milestones")["milestones"] if m["done"]],
        "objectives": [o["text"] for o in get("/objectives")],
    }


def test_the_owner_sees_the_club_and_exactly_who_could_open_it(world) -> None:
    r = client.get(f"/projects/{world['pid']}/move", headers=world["student"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["can_move"] is True
    [target] = body["targets"]
    assert target["workspace_id"] == world["club"]["id"]
    # It moves as private: the club's owner and lead can open it; the mentor and
    # member can't (no mentor is assigned, and it isn't shared with the club).
    assert target["viewers"] == [{"name": "Leo Lead", "role": "Lead"}, {"name": "Olivia Owner", "role": "Owner"}]
    assert target["others"] == 2


def test_moving_keeps_everything_and_follows_the_warning(world) -> None:
    pid, club = world["pid"], world["club"]
    before = _snapshot(world["student"], pid)
    assert all(before.values())

    r = client.post(f"/projects/{pid}/move", json={"workspace_id": club["id"]}, headers=world["student"])
    assert r.status_code == 200, r.text
    assert r.json()["workspace_id"] == club["id"]

    # Nothing was lost or copied.
    assert _snapshot(world["student"], pid) == before
    assert client.patch(f"/projects/{pid}", json={"title": "Music and focus"}, headers=world["student"]).status_code == 200

    # Exactly the people the warning named can open it.
    assert client.get(f"/projects/{pid}", headers=world["owner"]).status_code == 200
    assert client.get(f"/projects/{pid}", headers=world["lead"]).status_code == 200
    for who in ("mentor", "member"):
        assert client.get(f"/projects/{pid}", headers=world[who]).status_code == 403
    assert client.get(f"/projects/{pid}", headers=world["outsider"]).status_code in (403, 404)

    # It's listed in the club for the student and the owner, not in the personal workspace.
    assert pid in [p["id"] for p in client.get(f"/projects?workspace_id={club['id']}", headers=world["student"]).json()]
    assert pid not in [p["id"] for p in client.get(f"/projects?workspace_id={world['personal']['id']}", headers=world["student"]).json()]
    assert pid in [p["project_id"] for p in client.get(f"/workspaces/{club['id']}/projects", headers=world["owner"]).json()]
    assert pid not in [p["project_id"] for p in client.get(f"/workspaces/{club['id']}/projects", headers=world["member"]).json()]

    # The club's feed says so, to people who may open it only.
    owner_feed = client.get(f"/workspaces/{club['id']}/activity", headers=world["owner"]).json()
    assert any(a["action"] == "project_moved_in" and a["project_id"] == pid for a in owner_feed)
    member_feed = client.get(f"/workspaces/{club['id']}/activity", headers=world["member"]).json()
    assert not any(a["project_id"] == pid for a in member_feed)

    # Once in a club it can't be moved again.
    again = client.get(f"/projects/{pid}/move", headers=world["student"]).json()
    assert again["can_move"] is False and "personal workspace" in again["reason"]


def test_only_the_owner_can_move_it(world) -> None:
    pid, club = world["pid"], world["club"]
    for who in ("owner", "lead", "member", "outsider"):
        r = client.post(f"/projects/{pid}/move", json={"workspace_id": club["id"]}, headers=world[who])
        assert r.status_code in (403, 404), (who, r.status_code)
    detail = client.get(f"/projects/{pid}", headers=world["student"]).json()
    assert detail["workspace_id"] == world["personal"]["id"]


def test_only_into_a_club_the_student_belongs_to(world) -> None:
    other, _ = _register("Other Owner")
    elsewhere = client.post("/workspaces", json={"name": f"Westbrook {uuid.uuid4().hex[:4]}"}, headers=other).json()
    for target in (elsewhere["id"], world["personal"]["id"], 999_999):
        r = client.post(f"/projects/{world['pid']}/move", json={"workspace_id": target}, headers=world["student"])
        assert r.status_code == 403, (target, r.text)
    assert client.get(f"/projects/{world['pid']}", headers=world["student"]).json()["workspace_id"] == world["personal"]["id"]


def test_not_into_an_archived_club(world) -> None:
    club = world["club"]
    assert client.post(f"/workspaces/{club['id']}/archive", headers=world["owner"]).status_code == 200
    body = client.get(f"/projects/{world['pid']}/move", headers=world["student"]).json()
    assert body["can_move"] is False and body["targets"] == []
    r = client.post(f"/projects/{world['pid']}/move", json={"workspace_id": club["id"]}, headers=world["student"])
    assert r.status_code == 403


def test_a_student_in_no_club_is_told_to_join_one() -> None:
    headers, _ = _register("Lone Student")
    pid = client.post("/projects", json={"title": "Solo", "initial_question": "Do plants like music?", "grade_level": 9,
                                         "project_type": "scientific", "category": "environmental_science"}, headers=headers).json()["id"]
    body = client.get(f"/projects/{pid}/move", headers=headers).json()
    assert body == {"can_move": False, "reason": "Join a club workspace first, then you can move this project into it.", "targets": []}


def test_the_audience_check_changes_nothing(world) -> None:
    client.get(f"/projects/{world['pid']}/move", headers=world["student"])
    detail = client.get(f"/projects/{world['pid']}", headers=world["student"]).json()
    assert detail["workspace_id"] == world["personal"]["id"]


def test_team_projects_never_move(world) -> None:
    from types import SimpleNamespace

    from app.db.session import SessionLocal
    from app.services.project_move_service import why_not_movable

    with SessionLocal() as db:
        team_project = SimpleNamespace(owner_team_id=1, owner_id=None, workspace_id=world["personal"]["id"])
        assert why_not_movable(db, team_project, SimpleNamespace(id=1)) == "Team projects stay in the workspace their team belongs to."


def test_deleting_the_account_still_deletes_a_moved_project(world) -> None:
    pid = world["pid"]
    assert client.post(f"/projects/{pid}/move", json={"workspace_id": world["club"]["id"]}, headers=world["student"]).status_code == 200
    r = client.post("/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=world["student"])
    assert r.status_code in (200, 204), r.text
    assert client.get(f"/projects/{pid}", headers=world["owner"]).status_code == 404
