"""Deleting an account, and exporting everything it holds.

Deletion removes the person and everything that is theirs: their own
projects (with every record under them), their personal workspace and any
workspace only they belong to, their notebook, AI conversations, outreach
contacts, comments, activity, contributions, memberships and pending
invitations. Shared records other people depend on, such as a team's project
or a workspace's teams, stay, with the deleted person's name taken off them.

One thing blocks deletion: being the only owner of a workspace that other
people still use. Deleting then would leave them with nobody who can manage
it, so the person is asked to make someone else an owner first.
"""

from __future__ import annotations

from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.models.assistant import AIConversation, AIMessage, AIUsage
from app.models.enums import WorkspaceRole
from app.models.outreach import OutreachContact
from app.models.progress import Bookmark, ProjectGraph, ProjectMilestone, ResearchSession, WeeklyObjective
from app.models.project import InterviewAnswerVersion, InterviewTurn, Project, QuestionRevision, User, utcnow
from app.models.security import PasswordResetToken, RateLimitHit
from app.models.team import Team, TeamContribution, TeamMembership
from app.models.workspace import (
    Evaluation,
    MentorComment,
    MockJudgeSession,
    NotebookEntry,
    PosterDraft,
    ResearchPlan,
    TimelineTask,
)
from app.models.workspace_org import (
    ProjectActivity,
    Workspace,
    WorkspaceInvitation,
    WorkspaceMembership,
)
from app.services import workspace_service

# Every table that hangs off a project, and is deleted with it.
PROJECT_CHILDREN = (
    Evaluation,
    InterviewAnswerVersion,  # before InterviewTurn: it points at the turn
    InterviewTurn,
    MentorComment,
    MockJudgeSession,
    NotebookEntry,
    PosterDraft,
    QuestionRevision,
    ResearchPlan,
    TimelineTask,
    ProjectMilestone,
    WeeklyObjective,
    ResearchSession,
    Bookmark,
    ProjectGraph,
    ProjectActivity,
    TeamContribution,
)
# Never exported: they are secrets, not the person's data.
_SECRET_COLUMNS = {"hashed_password", "token_hash"}


class AccountDeletionBlocked(Exception):
    def __init__(self, reasons: list[str]):
        super().__init__(" ".join(reasons))
        self.reasons = reasons


# --------------------------------------------------------------------------- #
# Deletion
# --------------------------------------------------------------------------- #


def _member_count(db: Session, workspace_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id)
    ) or 0


def _owner_count(db: Session, workspace_id: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(WorkspaceMembership)
        .where(WorkspaceMembership.workspace_id == workspace_id, WorkspaceMembership.role == WorkspaceRole.OWNER)
    ) or 0


def _memberships(db: Session, user: User) -> list[tuple[WorkspaceMembership, Workspace]]:
    return list(
        db.execute(
            select(WorkspaceMembership, Workspace)
            .join(Workspace, Workspace.id == WorkspaceMembership.workspace_id)
            .where(WorkspaceMembership.user_id == user.id)
        ).tuples()
    )


def _is_theirs_alone(db: Session, workspace: Workspace) -> bool:
    return workspace.is_personal or _member_count(db, workspace.id) <= 1


def deletion_blockers(db: Session, user: User) -> list[str]:
    reasons = []
    for membership, workspace in _memberships(db, user):
        if _is_theirs_alone(db, workspace) or membership.role != WorkspaceRole.OWNER:
            continue
        if _owner_count(db, workspace.id) <= 1:
            reasons.append(
                f"You are the only owner of “{workspace.name}”, which other people still use. "
                "Make one of them an owner from the workspace's Members page first."
            )
    return reasons


def _delete_project(db: Session, project_id: int) -> None:
    for model in PROJECT_CHILDREN:
        db.execute(delete(model).where(model.project_id == project_id))
    # Records that belong to someone else and only point at the project.
    db.execute(update(AIConversation).where(AIConversation.project_id == project_id).values(project_id=None))
    db.execute(update(OutreachContact).where(OutreachContact.project_id == project_id).values(project_id=None))
    db.execute(delete(Project).where(Project.id == project_id))


def _delete_workspace(db: Session, workspace_id: int) -> None:
    for project_id in db.scalars(select(Project.id).where(Project.workspace_id == workspace_id)).all():
        _delete_project(db, project_id)
    team_ids = db.scalars(select(Team.id).where(Team.workspace_id == workspace_id)).all()
    if team_ids:
        db.execute(delete(TeamContribution).where(TeamContribution.team_id.in_(team_ids)))
        db.execute(delete(TeamMembership).where(TeamMembership.team_id.in_(team_ids)))
        db.execute(delete(Team).where(Team.id.in_(team_ids)))
    db.execute(delete(ProjectActivity).where(ProjectActivity.workspace_id == workspace_id))
    db.execute(delete(WorkspaceInvitation).where(WorkspaceInvitation.workspace_id == workspace_id))
    db.execute(delete(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace_id))
    db.execute(delete(Workspace).where(Workspace.id == workspace_id))


def delete_account(db: Session, user: User) -> None:
    """Permanently delete ``user`` and their data. Raises AccountDeletionBlocked."""

    blockers = deletion_blockers(db, user)
    if blockers:
        raise AccountDeletionBlocked(blockers)

    uid = user.id
    for membership, workspace in _memberships(db, user):
        if _is_theirs_alone(db, workspace):
            _delete_workspace(db, workspace.id)
            continue
        for project_id in db.scalars(
            select(Project.id).where(Project.workspace_id == workspace.id, Project.owner_id == uid)
        ).all():
            _delete_project(db, project_id)
        workspace_service.remove_member(db, workspace.id, uid)

    # Anything left that points at them, anywhere.
    db.execute(update(Project).where(Project.mentor_id == uid).values(mentor_id=None))
    db.execute(update(Team).where(Team.mentor_id == uid).values(mentor_id=None))
    db.execute(update(Team).where(Team.created_by_id == uid).values(created_by_id=None))
    db.execute(update(Workspace).where(Workspace.created_by_id == uid).values(created_by_id=None))
    db.execute(delete(WorkspaceInvitation).where(WorkspaceInvitation.created_by_id == uid))
    db.execute(update(WorkspaceInvitation).where(WorkspaceInvitation.accepted_by_id == uid).values(accepted_by_id=None))
    db.execute(delete(MentorComment).where(MentorComment.author_id == uid))
    db.execute(delete(ProjectActivity).where(ProjectActivity.user_id == uid))
    db.execute(delete(TeamContribution).where(TeamContribution.user_id == uid))
    db.execute(update(TeamContribution).where(TeamContribution.requested_by_id == uid).values(requested_by_id=None))
    db.execute(delete(TeamMembership).where(TeamMembership.user_id == uid))
    conversation_ids = db.scalars(select(AIConversation.id).where(AIConversation.user_id == uid)).all()
    if conversation_ids:
        db.execute(delete(AIMessage).where(AIMessage.conversation_id.in_(conversation_ids)))
        db.execute(delete(AIConversation).where(AIConversation.id.in_(conversation_ids)))
    db.execute(delete(OutreachContact).where(OutreachContact.user_id == uid))
    db.execute(update(ProjectMilestone).where(ProjectMilestone.completed_by_id == uid).values(completed_by_id=None))
    db.execute(update(WeeklyObjective).where(WeeklyObjective.created_by_id == uid).values(created_by_id=None))
    db.execute(update(ResearchSession).where(ResearchSession.user_id == uid).values(user_id=None))
    db.execute(update(Bookmark).where(Bookmark.created_by_id == uid).values(created_by_id=None))
    db.execute(update(ProjectGraph).where(ProjectGraph.created_by_id == uid).values(created_by_id=None))
    # The spend stays on the month's ledger; only the link to the person goes.
    db.execute(update(AIUsage).where(AIUsage.user_id == uid).values(user_id=None))
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == uid))
    email = user.email.lower()
    db.execute(
        delete(RateLimitHit).where(
            or_(RateLimitHit.bucket == f"login-email:{email}", RateLimitHit.bucket == f"forgot-email:{email}")
        )
    )
    db.execute(delete(User).where(User.id == uid))
    db.commit()
    db.expunge_all()


# --------------------------------------------------------------------------- #
# Export
# --------------------------------------------------------------------------- #


def _row(obj: Any) -> dict:
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in _SECRET_COLUMNS}


def _rows(db: Session, model, *conditions) -> list[dict]:
    return [_row(r) for r in db.scalars(select(model).where(*conditions))]


def export_account(db: Session, user: User) -> dict:
    """Everything stored about ``user``, as JSON-ready data."""

    uid = user.id
    memberships = _memberships(db, user)
    own_projects = []
    for project in db.scalars(select(Project).where(Project.owner_id == uid)):
        record = _row(project)
        for model in PROJECT_CHILDREN:
            record[model.__tablename__] = _rows(db, model, model.project_id == project.id)
        own_projects.append(record)

    team_ids = db.scalars(select(TeamMembership.team_id).where(TeamMembership.user_id == uid)).all()
    team_projects = [
        {
            "project": _row(project),
            "my_contributions": _rows(
                db, TeamContribution, TeamContribution.project_id == project.id, TeamContribution.user_id == uid
            ),
        }
        for project in db.scalars(select(Project).where(Project.owner_team_id.in_(team_ids or [-1])))
    ]

    conversations = []
    for conversation in db.scalars(select(AIConversation).where(AIConversation.user_id == uid)):
        record = _row(conversation)
        record["messages"] = _rows(db, AIMessage, AIMessage.conversation_id == conversation.id)
        conversations.append(record)

    return jsonable_encoder(
        {
            "exported_at": utcnow(),
            "about": "Everything Research Coach stores about your account. Passwords are stored "
            "only as a one-way hash and are not included.",
            "account": _row(user),
            "workspaces": [
                {"workspace": workspace.name, "role": membership.role, "joined_at": membership.joined_at}
                for membership, workspace in memberships
            ],
            "projects": own_projects,
            "team_projects": team_projects,
            "ai_conversations": conversations,
            "outreach_contacts": _rows(db, OutreachContact, OutreachContact.user_id == uid),
            "comments_written": _rows(db, MentorComment, MentorComment.author_id == uid),
            "activity": _rows(db, ProjectActivity, ProjectActivity.user_id == uid),
        }
    )
