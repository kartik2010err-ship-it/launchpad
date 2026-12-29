"""Graphs made from a student's own CSV data.

The browser parses the CSV and sends the table; the server checks it and
stores it with the chart settings. Reading is open to anyone who can see the
project; changing graphs is the project's own students only.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user, get_editable_project, get_project
from app.db.session import get_db
from app.models.progress import ProjectGraph
from app.models.project import Project, User

router = APIRouter(prefix="/projects/{project_id}/graphs", tags=["graphs"])

KINDS = ("bar", "line", "scatter")
MAX_GRAPHS = 50
MAX_COLUMNS = 20
MAX_ROWS = 2000
MAX_CELL = 100
MAX_BYTES = 400_000
MAX_SERIES = {"bar": 4, "line": 4, "scatter": 3}

_NUMBER = re.compile(r"^[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?$")
_THOUSANDS = re.compile(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$")


def as_number(cell: str | None) -> float | None:
    """The same rule as the browser: plain numbers, optional thousands commas
    and a trailing %; anything else is text."""
    if cell is None:
        return None
    value = cell.strip().rstrip("%").strip()
    if _THOUSANDS.match(value):
        value = value.replace(",", "")
    if not _NUMBER.match(value):
        return None
    return float(value)


def _unprocessable(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, message)


def _check_chart(kind: str, columns: list[str], rows: list[list[str]], x: int, ys: list[int]) -> None:
    if kind not in KINDS:
        raise _unprocessable("Choose a bar, line or scatter graph.")
    if not 0 <= x < len(columns):
        raise _unprocessable("Choose a column for the x-axis.")
    if not ys:
        raise _unprocessable("Choose at least one column to plot.")
    if len(set(ys)) != len(ys) or x in ys:
        raise _unprocessable("Each column can be used once, and not on both axes.")
    if any(not 0 <= y < len(columns) for y in ys):
        raise _unprocessable("A chosen column doesn't exist.")
    limit = MAX_SERIES[kind]
    if len(ys) > limit:
        raise _unprocessable(f"A {kind} graph can show at most {limit} columns, so it stays readable.")
    for y in ys:
        if not any(as_number(row[y]) is not None for row in rows):
            raise _unprocessable(f"“{columns[y]}” has no numbers in it, so it can't be plotted.")
    if kind == "scatter" and sum(as_number(row[x]) is not None for row in rows) < 2:
        raise _unprocessable(f"A scatter graph needs numbers on the x-axis, and “{columns[x]}” doesn't have them.")


class GraphIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: str
    source_name: str | None = Field(default=None, max_length=200)
    columns: list[str]
    rows: list[list[str]]
    x_column: int = 0
    y_columns: list[int]
    x_label: str | None = Field(default=None, max_length=100)
    y_label: str | None = Field(default=None, max_length=100)
    caption: str | None = Field(default=None, max_length=2000)

    @field_validator("columns")
    @classmethod
    def _columns(cls, v: list[str]) -> list[str]:
        if not 2 <= len(v) <= MAX_COLUMNS:
            raise ValueError(f"A graph needs between 2 and {MAX_COLUMNS} columns.")
        cleaned = [(name or "").strip()[:80] or f"Column {i + 1}" for i, name in enumerate(v)]
        return cleaned

    @field_validator("rows")
    @classmethod
    def _rows(cls, v: list[list[str]]) -> list[list[str]]:
        if not v:
            raise ValueError("The file has no rows of data.")
        if len(v) > MAX_ROWS:
            raise ValueError(f"Graphs can use up to {MAX_ROWS} rows.")
        return [[(cell or "").strip()[:MAX_CELL] for cell in row] for row in v]


class GraphUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    kind: str | None = None
    x_column: int | None = None
    y_columns: list[int] | None = None
    x_label: str | None = Field(default=None, max_length=100)
    y_label: str | None = Field(default=None, max_length=100)
    caption: str | None = Field(default=None, max_length=2000)
    on_poster: bool | None = None


class GraphOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    kind: str
    source_name: str | None
    columns: list[str]
    rows: list[list[str]]
    x_column: int
    y_columns: list[int]
    x_label: str | None
    y_label: str | None
    caption: str | None
    on_poster: bool
    created_at: datetime
    updated_at: datetime


def _graph(db: Session, project: Project, graph_id: int) -> ProjectGraph:
    row = db.get(ProjectGraph, graph_id)
    if row is None or row.project_id != project.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Graph not found.")
    return row


def _blank(value: str | None) -> str | None:
    return (value or "").strip() or None


@router.get("", response_model=list[GraphOut])
def list_graphs(project: Project = Depends(get_project), db: Session = Depends(get_db)) -> list[ProjectGraph]:
    return list(
        db.scalars(
            select(ProjectGraph).where(ProjectGraph.project_id == project.id).order_by(ProjectGraph.created_at.desc())
        )
    )


@router.post("", response_model=GraphOut, status_code=status.HTTP_201_CREATED)
def add_graph(
    payload: GraphIn,
    project: Project = Depends(get_editable_project),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> ProjectGraph:
    if any(len(row) != len(payload.columns) for row in payload.rows):
        raise _unprocessable("Every row needs one value per column.")
    if len(json.dumps(payload.rows)) > MAX_BYTES:
        raise _unprocessable("That table is too large to graph here. Use fewer rows or columns.")
    _check_chart(payload.kind, payload.columns, payload.rows, payload.x_column, payload.y_columns)
    count = db.scalar(select(func.count()).select_from(ProjectGraph).where(ProjectGraph.project_id == project.id))
    if (count or 0) >= MAX_GRAPHS:
        raise _unprocessable(f"A project can hold {MAX_GRAPHS} graphs. Remove one you no longer need.")
    row = ProjectGraph(
        project_id=project.id,
        created_by_id=user.id,
        title=payload.title.strip(),
        kind=payload.kind,
        source_name=_blank(payload.source_name),
        columns=payload.columns,
        rows=payload.rows,
        x_column=payload.x_column,
        y_columns=payload.y_columns,
        x_label=_blank(payload.x_label),
        y_label=_blank(payload.y_label),
        caption=_blank(payload.caption),
        on_poster=False,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/{graph_id}", response_model=GraphOut)
def update_graph(
    graph_id: int,
    payload: GraphUpdate,
    project: Project = Depends(get_editable_project),
    db: Session = Depends(get_db),
) -> ProjectGraph:
    row = _graph(db, project, graph_id)
    data = payload.model_dump(exclude_unset=True)
    kind = data.get("kind") or row.kind
    x = row.x_column if data.get("x_column") is None else data["x_column"]
    ys = row.y_columns if data.get("y_columns") is None else data["y_columns"]
    _check_chart(kind, row.columns, row.rows, x, ys)
    row.kind, row.x_column, row.y_columns = kind, x, ys
    if data.get("title"):
        row.title = data["title"].strip()
    for key in ("x_label", "y_label", "caption"):
        if key in data:
            setattr(row, key, _blank(data[key]))
    if data.get("on_poster") is not None:
        row.on_poster = data["on_poster"]
    db.commit()
    db.refresh(row)
    return row


@router.delete("/{graph_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def remove_graph(
    graph_id: int, project: Project = Depends(get_editable_project), db: Session = Depends(get_db)
) -> None:
    db.delete(_graph(db, project, graph_id))
    db.commit()
