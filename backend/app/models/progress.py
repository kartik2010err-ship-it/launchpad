"""Project milestones: the seven steps the progress bar counts."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base
from app.models.project import utcnow


class ProjectMilestone(Base):
    """One reached milestone. A row exists only once the milestone is done.

    ``source`` says how it was reached: ``auto`` when the app found the
    evidence itself (``evidence`` says what), ``manual`` when the student
    marked it with a ``note``. A reached milestone stays reached even if the
    evidence later changes, so progress never silently goes backwards.
    """

    __tablename__ = "project_milestones"
    __table_args__ = (UniqueConstraint("project_id", "key", name="uq_project_milestone"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(40))
    source: Mapped[str] = mapped_column(String(10))
    evidence: Mapped[str | None] = mapped_column(Text, default=None)
    note: Mapped[str | None] = mapped_column(Text, default=None)
    completed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
