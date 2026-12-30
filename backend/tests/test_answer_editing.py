"""Students can go back and change interview answers without losing anything."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.project import Project
from app.services import answer_history_service, assistant_context

client = TestClient(app)
PASSWORD = "answer-pass-1234"

GOOD = {
    "goal": "To find out whether lyrical music lowers how many words 10th graders recall after studying a list.",
    "independent_variable": "The music played while studying: silence, instrumental music, or pop music with lyrics.",
    "regulated": "No. Only volunteer classmates answering a word-recall quiz, with no risk and no personal data.",
}


def _register(name: str) -> tuple[dict, int]:
    email = f"answers-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/auth/register", json={"name": name, "email": email, "password": PASSWORD,
                                            "birth_month": 1, "birth_year": 2008})
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return headers, client.get("/auth/me", headers=headers).json()["id"]


def _new_project(headers: dict, workspace_id: int | None = None) -> dict:
    body = {"title": "Music and studying", "initial_question": "Does music affect how much students remember?",
            "grade_level": 10, "project_type": "scientific", "category": "behavioral_social_science"}
    if workspace_id:
        body["workspace_id"] = workspace_id
    r = client.post("/projects", json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def _answer_open_questions(headers: dict, pid: int, text: str | None = None) -> dict:
    project = client.get(f"/projects/{pid}", headers=headers).json()
    open_turns = [t for t in project["interview_turns"] if not t["answer_text"]]
    answers = [{"question_key": t["question_key"],
                "answer": text or GOOD.get(t["question_key"], f"A specific answer about {t['question_text'].lower()}")}
               for t in open_turns]
    r = client.post(f"/projects/{pid}/interview", json={"answers": answers, "max_questions": 3}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _answers(headers: dict, pid: int) -> dict:
    r = client.get(f"/projects/{pid}/answers", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _find(history: dict, key: str) -> dict:
    return next(a for rnd in history["rounds"] for a in rnd["answers"] if a["question_key"] == key)


def _edit(headers: dict, pid: int, turn_id: int, text: str):
    return client.put(f"/projects/{pid}/answers/{turn_id}", json={"answer": text}, headers=headers)


@pytest.fixture()
def student() -> dict:
    headers, _ = _register("Sam Student")
    project = _new_project(headers)
    _answer_open_questions(headers, project["id"])
    return {"headers": headers, "pid": project["id"]}


# --------------------------------------------------------------------------- #
# What's possible
# --------------------------------------------------------------------------- #


def test_answers_are_grouped_by_round(student):
    h, pid = student["headers"], student["pid"]
    _answer_open_questions(h, pid)  # round 2
    history = _answers(h, pid)
    assert [r["number"] for r in history["rounds"]] == [1, 2]
    assert {a["question_key"] for a in history["rounds"][0]["answers"]} == set(GOOD)
    assert len(history["rounds"][1]["answers"]) >= 1
    assert history["can_edit"] is True


def test_editing_keeps_the_old_version_and_it_can_be_restored(student):
    h, pid = student["headers"], student["pid"]
    goal = _find(_answers(h, pid), "goal")
    original = goal["answer_text"]

    r = _edit(h, pid, goal["turn_id"], "To measure whether pop lyrics reduce recall of a 30-word list.")
    assert r.status_code == 200, r.text
    assert r.json()["changed"] is True
    assert r.json()["critique"]["question_key"] == "goal"
    edited = _find(r.json()["history"], "goal")
    assert edited["answer_text"].startswith("To measure whether pop lyrics")
    assert [v["answer_text"] for v in edited["versions"]] == [original]

    r = client.post(f"/projects/{pid}/answers/{goal['turn_id']}/restore",
                    json={"version_id": edited["versions"][0]["id"]}, headers=h)
    assert r.status_code == 200, r.text
    restored = _find(r.json()["history"], "goal")
    assert restored["answer_text"] == original
    # Restoring is an edit too: the replaced text is kept, nothing is deleted.
    assert [v["answer_text"] for v in restored["versions"]] == [
        "To measure whether pop lyrics reduce recall of a 30-word list.", original]


def test_the_project_record_and_engine_use_the_new_answer(student):
    h, pid = student["headers"], student["pid"]
    iv = _find(_answers(h, pid), "independent_variable")
    _edit(h, pid, iv["turn_id"], "Volume of the music: 0, 40 or 70 decibels, measured with a phone meter.")
    turns = client.get(f"/projects/{pid}", headers=h).json()["interview_turns"]
    assert next(t for t in turns if t["question_key"] == "independent_variable")["answer_text"].startswith("Volume")
    plan = client.post(f"/projects/{pid}/research-plan", headers=h).json()
    assert "decibels" in str(plan["content"])


def test_saving_the_same_text_changes_nothing(student):
    h, pid = student["headers"], student["pid"]
    goal = _find(_answers(h, pid), "goal")
    r = _edit(h, pid, goal["turn_id"], "  " + goal["answer_text"] + " ")
    assert r.status_code == 200 and r.json()["changed"] is False
    assert _find(r.json()["history"], "goal")["versions"] == []


def test_bad_edits_are_refused(student):
    h, pid = student["headers"], student["pid"]
    history = _answers(h, pid)
    goal, iv = _find(history, "goal"), _find(history, "independent_variable")
    assert _edit(h, pid, goal["turn_id"], "   ").status_code == 400
    assert _edit(h, pid, 999999, "Something").status_code == 400
    unanswered = next(t for t in client.get(f"/projects/{pid}", headers=h).json()["interview_turns"]
                      if not t["answer_text"])
    assert _edit(h, pid, unanswered["id"], "Something").status_code == 400
    # A version from another answer can't be restored into this one.
    _edit(h, pid, iv["turn_id"], "Room temperature, which I will change between 18 and 26 degrees C.")
    iv_version = _find(_answers(h, pid), "independent_variable")["versions"][0]["id"]
    r = client.post(f"/projects/{pid}/answers/{goal['turn_id']}/restore", json={"version_id": iv_version}, headers=h)
    assert r.status_code == 400


def test_answering_again_in_the_interview_keeps_the_earlier_answer(student):
    h, pid = student["headers"], student["pid"]
    r = client.post(f"/projects/{pid}/interview", json={"answers": [
        {"question_key": "goal", "answer": "To see if pop lyrics lower recall scores on a word-list test."}
    ], "max_questions": 3}, headers=h)
    assert r.status_code == 200
    goal = _find(_answers(h, pid), "goal")
    assert goal["answer_text"].startswith("To see if pop lyrics")
    assert [v["answer_text"] for v in goal["versions"]] == [GOOD["goal"]]


# --------------------------------------------------------------------------- #
# Out of date, never silently redone
# --------------------------------------------------------------------------- #


def _outdated(history: dict) -> dict:
    return {item["key"]: item for item in history["outdated"]}


def test_changing_an_answer_marks_results_out_of_date_until_updated(student):
    h, pid = student["headers"], student["pid"]
    assert client.post(f"/projects/{pid}/evaluate", headers=h).status_code == 200
    assert client.post(f"/projects/{pid}/research-plan", headers=h).status_code == 200
    items = _outdated(_answers(h, pid))
    assert set(items) == {"evaluation", "research_plan"}
    assert not any(i["out_of_date"] for i in items.values())

    goal = _find(_answers(h, pid), "goal")
    _edit(h, pid, goal["turn_id"], "To test whether lyrics, not melody, lower recall of a 30-word list.")
    items = _outdated(_answers(h, pid))
    assert items["evaluation"]["out_of_date"] and items["research_plan"]["out_of_date"]
    assert items["evaluation"]["changes"] == [f"Changed your answer to “{goal['question_text']}”"]
    assert "rules and safety" in items["evaluation"]["label"]

    # Nothing was regenerated behind the student's back.
    assert len(client.get(f"/projects/{pid}/score-history", headers=h).json()) == 1

    r = client.post(f"/projects/{pid}/outdated/update", headers=h)
    assert r.status_code == 200, r.text
    assert not any(i["out_of_date"] for i in r.json()["outdated"])
    # The earlier evaluation is kept: score history now has both.
    assert len(client.get(f"/projects/{pid}/score-history", headers=h).json()) == 2


def test_the_assistant_is_told_when_the_evaluation_is_out_of_date(student):
    h, pid = student["headers"], student["pid"]
    client.post(f"/projects/{pid}/evaluate", headers=h)
    goal = _find(_answers(h, pid), "goal")
    with SessionLocal() as db:
        context = assistant_context.build(db, db.get(Project, pid))
        assert context["evaluation"]["out_of_date"] is False
    _edit(h, pid, goal["turn_id"], "To test whether lyrics lower recall of a 30-word list in 10th graders.")
    with SessionLocal() as db:
        context = assistant_context.build(db, db.get(Project, pid))
        assert context["evaluation"]["out_of_date"] is True
        assert context["known"]["goal"].startswith("To test whether lyrics")


def test_question_grade_and_category_can_be_edited_and_mark_results_out_of_date(student):
    h, pid = student["headers"], student["pid"]
    client.post(f"/projects/{pid}/evaluate", headers=h)

    # The title is only a label: changing it leaves results current.
    r = client.patch(f"/projects/{pid}", json={"title": "Lyrics and memory"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "Lyrics and memory"
    assert not _outdated(_answers(h, pid))["evaluation"]["out_of_date"]
    assert client.patch(f"/projects/{pid}", json={"title": "     "}, headers=h).status_code == 422

    r = client.patch(f"/projects/{pid}", json={"grade_level": 11, "category": "behavioral_social_science"}, headers=h)
    assert r.status_code == 200 and r.json()["grade_level"] == 11
    assert _outdated(_answers(h, pid))["evaluation"]["out_of_date"]
    assert client.patch(f"/projects/{pid}", json={"grade_level": 4}, headers=h).status_code == 422
    assert client.patch(f"/projects/{pid}", json={"category": "astrology"}, headers=h).status_code == 422

    client.post(f"/projects/{pid}/outdated/update", headers=h)
    r = client.post(f"/projects/{pid}/question",
                    json={"question": "Do song lyrics lower 10th graders' recall of a 30-word list?"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["current_question"].startswith("Do song lyrics")
    # Every earlier question is kept as a revision.
    assert [rev["text"] for rev in r.json()["revisions"]][0] == "Does music affect how much students remember?"
    items = _outdated(_answers(h, pid))
    assert items["evaluation"]["changes"] == ["Changed your research question"]


def test_changing_answers_never_removes_milestones_notebook_or_poster(student):
    h, pid = student["headers"], student["pid"]
    assert client.post(f"/projects/{pid}/notebook", json={"entry_date": date.today().isoformat(),
                                                          "what_was_done": "Ran 3 trials"}, headers=h).status_code == 201
    assert client.put(f"/projects/{pid}/poster", json={"sections": {"hypothesis": "Lyrics lower recall."}},
                      headers=h).status_code == 200
    assert client.post(f"/projects/{pid}/milestones/background_research/complete", json={"note": "Read 5 papers"},
                       headers=h).status_code == 200
    done_before = {m["key"] for m in client.get(f"/projects/{pid}/milestones", headers=h).json()["milestones"] if m["done"]}
    assert "background_research" in done_before

    # Make every answer vague enough that the interview would hand it back.
    for answer in [a for rnd in _answers(h, pid)["rounds"] for a in rnd["answers"]]:
        assert _edit(h, pid, answer["turn_id"], "not sure").status_code == 200
    client.post(f"/projects/{pid}/outdated/update", headers=h)

    done_after = {m["key"] for m in client.get(f"/projects/{pid}/milestones", headers=h).json()["milestones"] if m["done"]}
    assert done_before <= done_after
    assert [e["what_was_done"] for e in client.get(f"/projects/{pid}/notebook", headers=h).json()] == ["Ran 3 trials"]
    assert client.get(f"/projects/{pid}/poster", headers=h).json()["sections"]["hypothesis"] == "Lyrics lower recall."


# --------------------------------------------------------------------------- #
# Permissions
# --------------------------------------------------------------------------- #


def test_only_people_who_can_edit_the_project_can_change_answers():
    student, _ = _register("Sam Student")
    owner, _ = _register("Olivia Owner")
    lead, lead_id = _register("Leo Lead")
    mentor, mentor_id = _register("Mia Mentor")
    member, _ = _register("Max Member")
    stranger, _ = _register("Oscar Outsider")
    club = client.post("/workspaces", json={"name": f"Club {uuid.uuid4().hex[:4]}"}, headers=owner).json()
    for headers in (student, lead, mentor, member):
        assert client.post("/workspaces/join", json={"join_code": club["join_code"]}, headers=headers).status_code == 200
    for uid, role in ((lead_id, "lead"), (mentor_id, "mentor")):
        assert client.patch(f"/workspaces/{club['id']}/members/{uid}", json={"role": role}, headers=owner).status_code == 200
    pid = _new_project(student, club["id"])["id"]
    assert client.patch(f"/workspaces/{club['id']}/projects/{pid}/mentor", json={"mentor_id": mentor_id},
                        headers=owner).status_code == 200
    _answer_open_questions(student, pid)
    client.post(f"/projects/{pid}/evaluate", headers=student)
    goal = _find(_answers(student, pid), "goal")

    for headers in (owner, lead, mentor):
        history = _answers(headers, pid)  # they can read the answers...
        assert history["can_edit"] is False
        assert _edit(headers, pid, goal["turn_id"], "Changed by someone else").status_code == 403
        assert client.post(f"/projects/{pid}/answers/{goal['turn_id']}/restore", json={"version_id": 1},
                           headers=headers).status_code == 403
        assert client.post(f"/projects/{pid}/interview", json={"answers": [
            {"question_key": "goal", "answer": "Changed by someone else"}], "max_questions": 3},
            headers=headers).status_code == 403
        assert client.post(f"/projects/{pid}/outdated/update", headers=headers).status_code == 403
        assert client.patch(f"/projects/{pid}", json={"grade_level": 9}, headers=headers).status_code == 403
    for headers in (member, stranger):
        assert client.get(f"/projects/{pid}/answers", headers=headers).status_code in (403, 404)
        assert _edit(headers, pid, goal["turn_id"], "Changed by someone else").status_code in (403, 404)

    assert _find(_answers(student, pid), "goal")["answer_text"] == GOOD["goal"]
    assert _edit(student, pid, goal["turn_id"], "My own change to my goal, word recall.").status_code == 200


# --------------------------------------------------------------------------- #
# Data lifecycle and older projects
# --------------------------------------------------------------------------- #


def test_export_includes_and_account_deletion_removes_answer_history(student):
    h, pid = student["headers"], student["pid"]
    goal = _find(_answers(h, pid), "goal")
    _edit(h, pid, goal["turn_id"], "A changed goal about lyrics and word recall.")
    export = client.get("/auth/me/export", headers=h).json()
    assert "interview_answer_versions" in str(export)
    assert GOOD["goal"] in str(export)
    r = client.post("/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=h)
    assert r.status_code in (200, 204), r.text
    with SessionLocal() as db:
        assert db.get(Project, pid) is None


def test_turns_from_before_rounds_were_recorded_are_grouped_by_when_they_were_asked():
    start = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    turn = lambda i, seconds, rnd=None: SimpleNamespace(  # noqa: E731
        id=i, asked_at=start + timedelta(seconds=seconds), round_number=rnd)
    turns = [turn(1, 0), turn(2, 0.01), turn(3, 0.02), turn(4, 300), turn(5, 300.01), turn(6, 900, 3)]
    assert answer_history_service.rounds(turns) == {1: 1, 2: 1, 3: 1, 4: 2, 5: 2, 6: 3}
    project = SimpleNamespace(interview_turns=turns)
    assert answer_history_service.next_round(project) == 4
