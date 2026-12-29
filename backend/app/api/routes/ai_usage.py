"""How much of this month's AI allowance the signed-in person has used."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.session import get_db
from app.models.project import User
from app.services.ai import usage

router = APIRouter(prefix="/ai", tags=["ai"])


class AIUsageOut(BaseModel):
    ai_on: bool
    used: int
    limit: int
    remaining: int
    resets_on: str
    paused_for_everyone: bool


@router.get("/usage", response_model=AIUsageOut)
def my_usage(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    return usage.status_for(db, user.id)
