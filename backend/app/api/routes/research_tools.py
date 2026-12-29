"""Notebook tools: the research timer and saved bookmarks.

Reading is open to anyone who can see the project; writing is the project's
own students only, the same rule as notebook entries.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_editable_project, get_project
from app.db.session import get_db
from app.models.progress import Bookmark, ResearchSession
from app.models.project import Project, User

router = APIRouter(prefix="/projects/{project_id}", tags=["notebook tools"])

MAX_SESSION_MINUTES = 12 * 60
MAX_BOOKMARKS = 500
MAX_TAGS = 10


# --------------------------------------------------------------------------- #
# Research timer
# --------------------------------------------------------------------------- #


class SessionIn(BaseModel):
    started_at: datetime
    ended_at: datetime
    note: str | None = Field(default=None, max_length=500)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    started_at: datetime
    ended_at: datetime
    minutes: int
    note: str | None


class SessionsOut(BaseModel):
    sessions: list[SessionOut]
    minutes_this_week: int
    minutes_total: int


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


@router.get("/research-sessions", response_model=SessionsOut)
def list_sessions(project: Project = Depends(get_project), db: Session = Depends(get_db)) -> SessionsOut:
    rows = list(
        db.scalars(
            select(ResearchSession)
            .where(ResearchSession.project_id == project.id)
            .order_by(ResearchSession.started_at.desc())
        )
    )
    now = datetime.now(timezone.utc)
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return SessionsOut(
        sessions=[SessionOut.model_validate(r) for r in rows[:20]],
        minutes_this_week=sum(r.minutes for r in rows if _aware(r.started_at) >= monday),
        minutes_total=sum(r.minutes for r in rows),
    )


@router.post("/research-sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def add_session(
    payload: SessionIn,
    project: Project = Depends(get_editable_project),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> ResearchSession:
    started, ended = _aware(payload.started_at), _aware(payload.ended_at)
    if ended <= started:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The session must end after it starts.")
    if ended > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "A session can't end in the future.")
    minutes = round((ended - started).total_seconds() / 60)
    if minutes < 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Sessions shorter than a minute aren't saved.")
    if minutes > MAX_SESSION_MINUTES:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "That session is longer than 12 hours. The timer was probably left running.",
        )
    row = ResearchSession(
        project_id=project.id,
        user_id=user.id,
        started_at=started,
        ended_at=ended,
        minutes=minutes,
        note=(payload.note or "").strip() or None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.delete(
    "/research-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None
)
def remove_session(
    session_id: int, project: Project = Depends(get_editable_project), db: Session = Depends(get_db)
) -> None:
    row = db.get(ResearchSession, session_id)
    if row is None or row.project_id != project.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found.")
    db.delete(row)
    db.commit()


# --------------------------------------------------------------------------- #
# Bookmarks
# --------------------------------------------------------------------------- #


def _clean_tags(tags: list[str]) -> list[str]:
    seen: list[str] = []
    for tag in tags:
        value = " ".join(tag.strip().lower().lstrip("#").split())[:30]
        if value and value not in seen:
            seen.append(value)
    if len(seen) > MAX_TAGS:
        raise ValueError(f"Use at most {MAX_TAGS} tags.")
    return seen


def _clean_url(url: str) -> str:
    value = url.strip()
    if value and "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or "." not in parsed.netloc:
        raise ValueError("Enter a web address, like https://example.org/paper.")
    return value


class BookmarkIn(BaseModel):
    url: str = Field(max_length=2000)
    title: str = Field(min_length=1, max_length=300)
    note: str | None = Field(default=None, max_length=5000)
    tags: list[str] = Field(default_factory=list)

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        return _clean_url(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return _clean_tags(v)


class BookmarkUpdate(BaseModel):
    url: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    note: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = None

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return None if v is None else _clean_url(v)

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else _clean_tags(v)


class BookmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    title: str
    note: str | None
    tags: list[str]
    created_at: datetime


def _bookmark(db: Session, project: Project, bookmark_id: int) -> Bookmark:
    row = db.get(Bookmark, bookmark_id)
    if row is None or row.project_id != project.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bookmark not found.")
    return row


@router.get("/bookmarks", response_model=list[BookmarkOut])
def list_bookmarks(
    q: str | None = None,
    tag: str | None = None,
    project: Project = Depends(get_project),
    db: Session = Depends(get_db),
) -> list[Bookmark]:
    rows = list(
        db.scalars(select(Bookmark).where(Bookmark.project_id == project.id).order_by(Bookmark.created_at.desc()))
    )
    if tag:
        wanted = tag.strip().lower()
        rows = [r for r in rows if wanted in (r.tags or [])]
    if q:
        words = q.lower().split()
        rows = [
            r
            for r in rows
            if all(
                w in " ".join([r.title, r.url, r.note or "", " ".join(r.tags or [])]).lower() for w in words
            )
        ]
    return rows


@router.post("/bookmarks", response_model=BookmarkOut, status_code=status.HTTP_201_CREATED)
def add_bookmark(
    payload: BookmarkIn,
    project: Project = Depends(get_editable_project),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> Bookmark:
    count = len(db.scalars(select(Bookmark.id).where(Bookmark.project_id == project.id)).all())
    if count >= MAX_BOOKMARKS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"A project can hold {MAX_BOOKMARKS} bookmarks.")
    row = Bookmark(
        project_id=project.id,
        created_by_id=user.id,
        url=payload.url,
        title=payload.title.strip(),
        note=(payload.note or "").strip() or None,
        tags=payload.tags,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/bookmarks/{bookmark_id}", response_model=BookmarkOut)
def update_bookmark(
    bookmark_id: int,
    payload: BookmarkUpdate,
    project: Project = Depends(get_editable_project),
    db: Session = Depends(get_db),
) -> Bookmark:
    row = _bookmark(db, project, bookmark_id)
    data = payload.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is not None:
        row.title = data["title"].strip()
    if "url" in data and data["url"] is not None:
        row.url = data["url"]
    if "note" in data:
        row.note = (data["note"] or "").strip() or None
    if "tags" in data and data["tags"] is not None:
        row.tags = data["tags"]
    db.commit()
    db.refresh(row)
    return row


@router.delete("/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def remove_bookmark(
    bookmark_id: int, project: Project = Depends(get_editable_project), db: Session = Depends(get_db)
) -> None:
    db.delete(_bookmark(db, project, bookmark_id))
    db.commit()
