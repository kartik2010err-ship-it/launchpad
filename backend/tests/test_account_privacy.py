"""Privacy: the age screen, exporting your data, and deleting your account.

Users are students, so these are held to the standard of "a parent asks us to
remove their child's data": everything personal must go, nothing belonging to
anyone else may break, and nobody under 13 gets an account.
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select

from app.api.routes.auth import is_old_enough
from app.db.session import SessionLocal, engine
from app.main import app
from app.models.enums import WorkspaceRole
from app.models.project import Project, User
from app.models.team import TeamContribution, TeamMembership
from app.models.workspace import MentorComment, NotebookEntry
from app.models.workspace_org import Workspace, WorkspaceMembership
from app.seed import run as seed_run
from app.services import workspace_service

PASSWORD = "coach1234"


@pytest.fixture(autouse=True)
def fresh_seed() -> None:
    seed_run()


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def auth(client, email, password=PASSWORD):
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def user_id(email: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def count(model, *where) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def delete_account(client, headers, password=PASSWORD, confirm="DELETE"):
    return client.post("/auth/delete-account", json={"password": password, "confirm": confirm}, headers=headers)


# --------------------------------------------------------------------------- #
# Age screen
# --------------------------------------------------------------------------- #


def register(client, birth_year, birth_month=1, **extra):
    email = f"age.{uuid.uuid4().hex[:8]}@example.edu"
    payload = {"name": "Age Check", "email": email, "password": "password1",
               "birth_year": birth_year, "birth_month": birth_month, **extra}
    return email, client.post("/auth/register", json=payload)


def test_under_13_cannot_create_an_account(client):
    today = date.today()
    email, response = register(client, today.year - 10)
    assert response.status_code == 403
    assert "13 or older" in response.json()["detail"]
    assert user_id(email) is None, "no account may be created for a child"


def test_13_and_over_can_create_an_account_and_the_birth_date_is_not_kept(client):
    today = date.today()
    email, response = register(client, today.year - 13, today.month)
    assert response.status_code == 201, response.text
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user.age_confirmed_at is not None
    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    assert not {"birth_year", "birth_month", "date_of_birth"} & columns


def test_the_age_screen_is_required_and_checked(client):
    response = client.post("/auth/register", json={"name": "No Age", "email": "noage@example.edu", "password": "password1"})
    assert response.status_code == 422
    _, future = register(client, date.today().year + 1)
    assert future.status_code == 422
    _, bad_month = register(client, 2000, 13)
    assert bad_month.status_code == 422


@pytest.mark.parametrize(
    ("born", "today", "ok"),
    [
        ((2013, 6), date(2026, 6, 1), True),    # 13 this month: counts
        ((2013, 7), date(2026, 6, 30), False),  # 13 next month: not yet
        ((2013, 1), date(2026, 1, 15), True),
        ((2014, 1), date(2026, 12, 31), False),
        ((1990, 12), date(2026, 1, 1), True),
    ],
)
def test_age_arithmetic(born, today, ok):
    assert is_old_enough(born[0], born[1], today) is ok


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #


def test_export_contains_my_work_and_no_secrets(client):
    headers = auth(client, "ava@example.edu")
    response = client.get("/auth/me/export", headers=headers)
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    data = response.json()
    assert data["account"]["email"] == "ava@example.edu"
    assert "hashed_password" not in response.text
    assert data["projects"], "her projects must be in her export"
    project = data["projects"][0]
    assert "notebook_entries" in project and "interview_turns" in project
    assert any(w["role"] for w in data["workspaces"])


def test_export_requires_sign_in(client):
    assert client.get("/auth/me/export").status_code == 401


def test_export_holds_only_my_data(client):
    data = client.get("/auth/me/export", headers=auth(client, "ava@example.edu")).json()
    ava = user_id("ava@example.edu")
    assert all(p["owner_id"] == ava for p in data["projects"])


# --------------------------------------------------------------------------- #
# Deletion
# --------------------------------------------------------------------------- #


def test_deleting_needs_the_password_and_the_word_delete(client):
    headers = auth(client, "ava@example.edu")
    assert delete_account(client, headers, password="wrong-password").status_code == 403
    assert delete_account(client, headers, confirm="delete please").status_code == 400
    assert user_id("ava@example.edu") is not None


def test_a_student_is_deleted_with_all_their_work_and_nobody_else_is_touched(client):
    ava = user_id("ava@example.edu")
    with SessionLocal() as db:
        her_projects = db.scalars(select(Project.id).where(Project.owner_id == ava)).all()
    others_before = count(Project, Project.owner_id != ava)
    users_before = count(User)
    assert her_projects and count(NotebookEntry, NotebookEntry.project_id.in_(her_projects)) >= 0

    headers = auth(client, "ava@example.edu")
    assert delete_account(client, headers).status_code == 204

    assert user_id("ava@example.edu") is None
    assert count(Project, Project.id.in_(her_projects)) == 0
    assert count(NotebookEntry, NotebookEntry.project_id.in_(her_projects)) == 0
    assert count(WorkspaceMembership, WorkspaceMembership.user_id == ava) == 0
    assert count(Workspace, Workspace.is_personal.is_(True), Workspace.created_by_id == ava) == 0
    assert count(Project, Project.owner_id != ava) == others_before, "other students' projects were affected"
    assert count(User) == users_before - 1

    # The old session and the old password are both dead.
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.post("/auth/login", json={"email": "ava@example.edu", "password": PASSWORD}).status_code == 401


def test_a_team_member_leaves_but_the_team_project_stays(client):
    arjun = user_id("arjun@example.edu")
    with SessionLocal() as db:
        team_ids = db.scalars(select(TeamMembership.team_id).where(TeamMembership.user_id == arjun)).all()
        team_projects = db.scalars(select(Project.id).where(Project.owner_team_id.in_(team_ids))).all()
    assert team_projects, "the seed puts arjun on a team with a shared project"

    assert delete_account(client, auth(client, "arjun@example.edu")).status_code == 204

    assert count(Project, Project.id.in_(team_projects)) == len(team_projects)
    assert count(TeamMembership, TeamMembership.user_id == arjun) == 0
    assert count(TeamContribution, TeamContribution.user_id == arjun) == 0
    # Teammates still open the project.
    maya = auth(client, "maya@example.edu")
    assert client.get(f"/projects/{team_projects[0]}", headers=maya).status_code == 200


def test_the_only_owner_of_a_shared_workspace_must_hand_it_over_first(client):
    headers = auth(client, "jordan@example.edu")
    blocked = delete_account(client, headers)
    assert blocked.status_code == 409
    assert "only owner" in blocked.json()["detail"]
    assert user_id("jordan@example.edu") is not None

    jordan = user_id("jordan@example.edu")
    with SessionLocal() as db:
        owned = db.execute(
            select(WorkspaceMembership.workspace_id).where(
                WorkspaceMembership.user_id == jordan, WorkspaceMembership.role == WorkspaceRole.OWNER
            )
        ).scalars().all()
        shared = []
        for workspace_id in owned:
            other = db.scalar(
                select(WorkspaceMembership).where(
                    WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.user_id != jordan
                )
            )
            if other:
                workspace_service.change_role(db, workspace_id, other.user_id, WorkspaceRole.OWNER)
                shared.append(workspace_id)
        db.commit()
    assert shared

    assert delete_account(client, headers).status_code == 204
    for workspace_id in shared:
        assert count(Workspace, Workspace.id == workspace_id) == 1, "a shared workspace must survive its owner leaving"


def test_an_advisor_is_deleted_and_their_students_keep_their_projects(client):
    mentor = user_id("andre@example.edu")
    with SessionLocal() as db:
        mentored = db.scalars(select(Project.id).where(Project.mentor_id == mentor)).all()
        comments = count(MentorComment, MentorComment.author_id == mentor)
    assert delete_account(client, auth(client, "andre@example.edu")).status_code == 204
    assert count(MentorComment, MentorComment.author_id == mentor) == 0
    assert count(Project, Project.id.in_(mentored)) == len(mentored)
    assert count(Project, Project.mentor_id == mentor) == 0
    assert comments >= 0
