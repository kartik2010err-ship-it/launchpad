"""Project progress: milestones reached and what to do next."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_editable_project, get_project, project_membership
from app.db.session import get_db
from app.models.project import Project, User
from app.models.workspace_org import WorkspaceMembership
from app.services import milestones, workspace_service

router = APIRouter(prefix="/projects/{project_id}/milestones", tags=["progress"])


class MarkDoneIn(BaseModel):
    note: str = Field(min_length=3, max_length=1000)

    @field_validator("note")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Say briefly what you finished.")
        return value.strip()


@router.get("")
def read_progress(
    project: Project = Depends(get_project),
    membership: WorkspaceMembership = Depends(project_membership),
    db: Session = Depends(get_db),
) -> dict:
    can_edit = workspace_service.can_edit_project(db, project, membership)
    return milestones.summary(db, project, can_edit)


@router.post("/{key}/complete")
def mark_done(
    key: str,
    payload: MarkDoneIn,
    project: Project = Depends(get_editable_project),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        milestones.mark_done(db, project, user, key, payload.note)
    except milestones.MilestoneError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return milestones.summary(db, project, can_edit=True)


@router.delete("/{key}")
def undo(
    key: str,
    project: Project = Depends(get_editable_project),
    db: Session = Depends(get_db),
) -> dict:
    try:
        milestones.undo(db, project, key)
    except milestones.MilestoneError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    return milestones.summary(db, project, can_edit=True)
