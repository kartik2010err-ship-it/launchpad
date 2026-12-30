"""Moving a student's own project from their personal workspace into a club.

Everything a project holds (notebook, research sessions, bookmarks, graphs,
poster, milestones, weekly objectives, timeline, interview, evaluations,
assistant chats) hangs off ``project_id``, so moving it is one column:
``workspace_id``. Nothing is copied and nothing is left behind.

The rules, kept deliberately narrow:

* Only the student who owns the project can move it. Team projects belong to a
  team, which lives in its own workspace, so they never move.
* It moves out of the student's personal workspace, never out of a club. A club
  project can carry mentor comments and an assigned mentor from that club;
  moving it on would hand those to a different set of people.
* It moves into a club the student is already a member of, which isn't archived.
* It arrives private, whatever the club's default for new projects, and with no
  mentor. The student sees exactly who can open it before confirming, and can
  share it with the whole club afterwards.
"""

from __future__ import annotations

from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import WORKSPACE_ROLE_LABELS, ProjectVisibility
from app.models.project import Project, User
from app.models.workspace_org import Workspace, WorkspaceMembership
from app.services import activity_service, workspace_service


class MoveNotAllowed(Exception):
    """The move breaks one of the rules above. The message is shown to the student."""


def why_not_movable(db: Session, project: Project, user: User) -> str | None:
    if project.owner_team_id is not None:
        return "Team projects stay in the workspace their team belongs to."
    if project.owner_id != user.id:
        return "Only the student who owns this project can move it."
    source = db.get(Workspace, project.workspace_id)
    if source is None or not source.is_personal:
        return "Only projects in your personal workspace can be moved into a club."
    return None


def _clubs_for(db: Session, user: User, exclude_id: int) -> list[Workspace]:
    return [
        ws
        for ws in workspace_service.workspaces_for(db, user.id)
        if not ws.is_personal and not ws.is_archived and ws.id != exclude_id
    ]


def _as_moved(project: Project, workspace: Workspace) -> SimpleNamespace:
    """The project as it will be after the move, for the permission checks.

    A stand-in rather than the real row, so working out who could see it never
    changes anything in the database.
    """
    return SimpleNamespace(
        id=project.id,
        workspace_id=workspace.id,
        owner_id=project.owner_id,
        owner_team_id=None,
        mentor_id=None,
        visibility=ProjectVisibility.PRIVATE,
    )


def audience(db: Session, project: Project, workspace: Workspace, user: User) -> tuple[list[dict], int]:
    """Who in ``workspace``, other than the student, could open the moved project.

    Uses the same ``can_view_project`` rule the API enforces on every request,
    so the warning can't drift from what actually happens.
    """
    moved = _as_moved(project, workspace)
    rows = db.execute(
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(WorkspaceMembership.workspace_id == workspace.id, WorkspaceMembership.user_id != user.id)
        .order_by(User.name)
    ).all()
    viewers: list[dict] = []
    others = 0
    for membership, person in rows:
        if workspace_service.can_view_project(db, moved, membership):  # type: ignore[arg-type]
            viewers.append({"name": person.name, "role": WORKSPACE_ROLE_LABELS[membership.role]})
        else:
            others += 1
    return viewers, others


def options(db: Session, project: Project, user: User) -> dict:
    reason = why_not_movable(db, project, user)
    if reason:
        return {"can_move": False, "reason": reason, "targets": []}
    targets = []
    for ws in _clubs_for(db, user, project.workspace_id):
        viewers, others = audience(db, project, ws, user)
        targets.append(
            {
                "workspace_id": ws.id,
                "name": ws.name,
                "organization_name": ws.organization_name,
                "viewers": viewers,
                "others": others,
            }
        )
    if not targets:
        return {"can_move": False, "reason": "Join a club workspace first, then you can move this project into it.", "targets": []}
    return {"can_move": True, "reason": None, "targets": targets}


def move(db: Session, project: Project, user: User, workspace_id: int) -> Project:
    reason = why_not_movable(db, project, user)
    if reason:
        raise MoveNotAllowed(reason)
    target = next((ws for ws in _clubs_for(db, user, project.workspace_id) if ws.id == workspace_id), None)
    if target is None:
        raise MoveNotAllowed("You can only move a project into a club you're a member of.")

    project.workspace_id = target.id
    project.visibility = ProjectVisibility.PRIVATE
    project.mentor_id = None
    activity_service.record(
        db,
        project=project,
        actor=user,
        action="project_moved_in",
        summary=f"{user.name} moved “{project.title}” into {target.name}",
    )
    db.commit()
    db.refresh(project)
    return project
