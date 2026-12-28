"""Project progress milestones.

Progress must be honest: a milestone completes on real evidence or on the
student's own note, never on a guess, and once reached it never silently goes
backwards. Only the project's owners can change it.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.enums import ProjectType
from app.seed import run as seed_run
from app.services import milestones
from app.services.poster import SCIENTIFIC_SECTIONS


@pytest.fixture(scope="module", autouse=True)
def seeded() -> None:
    seed_run()


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def auth(client: TestClient, email: str) -> dict[str, str]:
    token = client.post("/auth/login", json={"email": email, "password": "coach1234"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def new_project(client: TestClient, headers) -> int:
    response = client.post(
        "/projects",
        json={
            "title": "Salt and bean growth",
            "initial_question": "Does salt in water change how tall bean plants grow?",
            "grade_level": 10,
            "project_type": "scientific",
            "category": "environmental_science",
        },
        headers=headers,
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["id"]


def progress(client, pid, headers):
    response = client.get(f"/projects/{pid}/milestones", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def by_key(body, key):
    return next(m for m in body["milestones"] if m["key"] == key)


def test_a_new_project_starts_at_zero_with_the_question_next(client):
    headers = auth(client, "ava@example.edu")
    body = progress(client, new_project(client, headers), headers)
    assert body["percent"] == 0 and body["completed"] == 0 and body["total"] == 7
    assert body["next"]["key"] == "question"
    assert body["can_edit"] is True
    assert [m["key"] for m in body["milestones"]] == [
        "question", "background_research", "hypothesis", "method", "data", "analysis", "poster",
    ]
    assert all(m["how"] for m in body["milestones"]), "every milestone must say what counts"


def test_marking_a_milestone_done_with_a_note_counts_and_can_be_undone(client):
    headers = auth(client, "ava@example.edu")
    pid = new_project(client, headers)
    response = client.post(
        f"/projects/{pid}/milestones/background_research/complete",
        json={"note": "Read 4 papers on salinity stress in legumes"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    item = by_key(body, "background_research")
    assert item["done"] and item["source"] == "manual" and "salinity" in item["note"]
    assert body["percent"] == round(100 / 7)

    again = client.post(f"/projects/{pid}/milestones/background_research/complete",
                        json={"note": "twice"}, headers=headers)
    assert again.status_code == 400

    undone = client.delete(f"/projects/{pid}/milestones/background_research", headers=headers)
    assert undone.status_code == 200 and by_key(undone.json(), "background_research")["done"] is False


def test_a_note_is_required(client):
    headers = auth(client, "ava@example.edu")
    pid = new_project(client, headers)
    for note in ["", "  ", "ok"]:
        response = client.post(f"/projects/{pid}/milestones/data/complete", json={"note": note}, headers=headers)
        assert response.status_code == 422, note


def test_an_unknown_milestone_is_refused(client):
    headers = auth(client, "ava@example.edu")
    pid = new_project(client, headers)
    response = client.post(f"/projects/{pid}/milestones/winning/complete", json={"note": "I won"}, headers=headers)
    assert response.status_code == 400


def test_finishing_a_timeline_phase_completes_the_milestone_and_it_stays(client):
    headers = auth(client, "ava@example.edu")
    pid = new_project(client, headers)
    created = client.post(
        f"/projects/{pid}/timeline",
        json={"competition_key": "azsef", "competition_date": "2027-03-01", "hours_per_week": 6},
        headers=headers,
    )
    assert created.status_code in (200, 201), created.text
    tasks = [t for t in created.json()["tasks"] if t["phase"] == "experimentation"]
    assert tasks
    for task in tasks:
        r = client.patch(f"/projects/{pid}/tasks/{task['id']}", json={"status": "complete"}, headers=headers)
        assert r.status_code == 200, r.text

    item = by_key(progress(client, pid, headers), "data")
    assert item["done"] and item["source"] == "auto" and "experimentation" in item["evidence"]

    # Reopening a task later does not quietly take the milestone away.
    client.patch(f"/projects/{pid}/tasks/{tasks[0]['id']}", json={"status": "in_progress"}, headers=headers)
    assert by_key(progress(client, pid, headers), "data")["done"]

    # And a milestone the app completed can't be undone by hand.
    assert client.delete(f"/projects/{pid}/milestones/data", headers=headers).status_code == 400


def test_a_written_poster_completes_the_poster_milestone(client):
    headers = auth(client, "ava@example.edu")
    pid = new_project(client, headers)
    words = " ".join(["measured"] * 25)
    sections = {key: words for key, *_ in SCIENTIFIC_SECTIONS}
    sections[SCIENTIFIC_SECTIONS[0][0]] = "too short"
    assert client.put(f"/projects/{pid}/poster", json={"layout_key": None, "sections": sections}, headers=headers).status_code == 200
    assert not by_key(progress(client, pid, headers), "poster")["done"], "a stub section must not count"

    sections[SCIENTIFIC_SECTIONS[0][0]] = words
    client.put(f"/projects/{pid}/poster", json={"layout_key": None, "sections": sections}, headers=headers)
    assert by_key(progress(client, pid, headers), "poster")["done"]


def test_interview_evidence_rules():
    """The rules themselves, without the HTTP layer."""

    class P:
        project_type = ProjectType.SCIENTIFIC

    def evidence(accepted=(), score=None):
        return milestones.Evidence(P(), set(accepted), score, [], {})

    assert milestones._question(evidence(score=68))
    assert not milestones._question(evidence(score=67))
    assert not milestones._question(evidence(score=None))
    assert milestones._hypothesis(evidence(["prediction", "mechanism"]))
    assert not milestones._hypothesis(evidence(["prediction"]))
    assert milestones._method(evidence(["independent_variable", "dependent_variable", "measurement", "control"]))
    assert not milestones._method(evidence(["independent_variable", "dependent_variable", "measurement"]))
    assert milestones.BY_KEY["background_research"].detect(evidence(["prior_work"]))

    class Eng:
        project_type = ProjectType.ENGINEERING

    eng = milestones.Evidence(Eng(), {"success_metric", "constraints"}, None, [], {})
    assert milestones._hypothesis(eng)


def test_another_student_cannot_see_or_change_progress(client):
    owner = auth(client, "ava@example.edu")
    pid = new_project(client, owner)
    outsider = auth(client, "riley@example.edu")
    assert client.get(f"/projects/{pid}/milestones", headers=outsider).status_code in (403, 404)
    r = client.post(f"/projects/{pid}/milestones/data/complete", json={"note": "not mine"}, headers=outsider)
    assert r.status_code in (403, 404)


def test_an_advisor_can_view_but_not_change_a_students_progress(client):
    mentor = auth(client, "mentor@example.edu")
    me = client.get("/auth/me", headers=mentor).json()
    viewable = [p for p in client.get("/projects", headers=mentor).json() if p.get("owner_id") not in (None, me["id"])]
    assert viewable, "the seed should give the advisor a student project to oversee"
    pid = viewable[0]["id"]
    body = progress(client, pid, mentor)
    assert body["can_edit"] is False
    r = client.post(f"/projects/{pid}/milestones/data/complete", json={"note": "advisor tick"}, headers=mentor)
    assert r.status_code == 403
