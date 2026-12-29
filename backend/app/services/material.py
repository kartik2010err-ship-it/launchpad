"""What a student attaches to an assistant question: a graph, a bookmark or a
pasted passage, turned into facts both assistant engines can use.

Everything here is computed from the student's own material. Nothing is
estimated or filled in: a fact that can't be worked out is left out.
"""

from __future__ import annotations

import math
import re
from collections import OrderedDict
from statistics import mean, median, stdev

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.graphs import as_number
from app.models.progress import Bookmark, ProjectGraph
from app.models.project import Project

PASSAGE_MAX = 8000
MAX_GROUPS = 40
SAMPLE_ROWS = 60
SAMPLE_CHARS = 6000


def fmt(value: float | None) -> str:
    """Three significant figures, without trailing zeros or scientific notation for everyday sizes."""
    if value is None:
        return "–"
    if value == 0:
        return "0"
    digits = max(0, 3 - int(math.floor(math.log10(abs(value)))) - 1)
    text = f"{value:.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


# ------------------------------------------------------------------ graph -- #


def _pearson(xs: list[float], ys: list[float]) -> tuple[float, float] | None:
    """Correlation r and least-squares slope, or None when either side doesn't vary."""
    if len(xs) < 3:
        return None
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return sxy / math.sqrt(sxx * syy), sxy / sxx


def _outliers(points: list[tuple[str, float]], group_means: dict[str, float]) -> list[dict]:
    """Readings unusually far from their own group's mean: beyond 1.5 x IQR of
    those distances (needs at least 5 readings). Judging each reading against
    its group, not the pooled data, stops a genuinely different group from
    being flagged as a set of outliers."""
    if len(points) < 5:
        return []
    residuals = [(x, v, v - group_means[x]) for x, v in points]
    values = sorted(r for _, _, r in residuals)
    half = len(values) // 2
    q1 = median(values[:half])
    q3 = median(values[half + (len(values) % 2):])
    spread = q3 - q1
    if spread == 0:
        return []
    low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
    return [{"x": x, "value": v} for x, v, r in residuals if r < low or r > high][:5]


def summarize_graph(graph: ProjectGraph) -> dict:
    columns: list[str] = list(graph.columns or [])
    rows: list[list[str]] = list(graph.rows or [])
    xi = graph.x_column

    def cell(row: list[str], i: int) -> str:
        return (row[i] if i < len(row) and row[i] is not None else "").strip()

    x_values = [cell(r, xi) for r in rows if cell(r, xi)]
    numeric_x = bool(x_values) and all(as_number(v) is not None for v in x_values)

    series = []
    for yi in graph.y_columns or []:
        groups: OrderedDict[str, list[float]] = OrderedDict()
        points: list[tuple[str, float]] = []
        skipped = 0
        for row in rows:
            x, y = cell(row, xi), as_number(cell(row, yi))
            if not x or y is None:
                skipped += 1
                continue
            groups.setdefault(x, []).append(y)
            points.append((x, y))
        if not points:
            series.append({"name": columns[yi] if yi < len(columns) else "values", "n_values": 0, "skipped": skipped})
            continue
        stats = [
            {
                "x": x,
                "n": len(vals),
                "mean": mean(vals),
                "sd": stdev(vals) if len(vals) > 1 else None,
                "min": min(vals),
                "max": max(vals),
            }
            for x, vals in groups.items()
        ]
        highest = max(stats, key=lambda g: g["mean"])
        lowest = min(stats, key=lambda g: g["mean"])
        trend = None
        if numeric_x and len(groups) >= 3:
            fit = _pearson([as_number(x) for x, _ in points], [v for _, v in points])
            if fit is not None:
                r, slope = fit
                trend = {
                    "r": r,
                    "slope": slope,
                    "direction": "rises" if r >= 0.3 else "falls" if r <= -0.3 else "none",
                }
        series.append(
            {
                "name": columns[yi] if yi < len(columns) else "values",
                "n_values": len(points),
                "skipped": skipped,
                "groups": stats[:MAX_GROUPS],
                "group_count": len(stats),
                "smallest_group_n": min(g["n"] for g in stats),
                "highest": {"x": highest["x"], "mean": highest["mean"], "sd": highest["sd"], "n": highest["n"]},
                "lowest": {"x": lowest["x"], "mean": lowest["mean"], "sd": lowest["sd"], "n": lowest["n"]},
                "min": min(v for _, v in points),
                "max": max(v for _, v in points),
                "trend": trend,
                "outliers": _outliers(points, {g["x"]: g["mean"] for g in stats}),
            }
        )

    keep = [xi, *(graph.y_columns or [])]
    sample_lines = [",".join(columns[i] if i < len(columns) else "" for i in keep)]
    for row in rows[:SAMPLE_ROWS]:
        sample_lines.append(",".join(cell(row, i) for i in keep))
    sample = "\n".join(sample_lines)[:SAMPLE_CHARS]

    return {
        "kind": "graph",
        "title": graph.title,
        "chart": graph.kind,
        "x_label": graph.x_label or (columns[xi] if xi < len(columns) else "x"),
        "y_label": graph.y_label or "",
        "numeric_x": numeric_x,
        "rows_total": len(rows),
        "caption": graph.caption or "",
        "series": series,
        "data_sample_csv": sample,
        "data_sample_rows": min(len(rows), SAMPLE_ROWS),
    }


# ---------------------------------------------------------------- passage -- #

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])")
_FINDING = re.compile(
    r"\b(we found|found that|results? (?:show|showed|indicate|indicated|suggest|suggested)|"
    r"conclud\w*|suggests?|demonstrat\w*|significant(?:ly)?|associated with|led to|"
    r"increased|decreased|reduced|improved|compared (?:to|with))\b",
    re.IGNORECASE,
)
_SAMPLE = re.compile(
    r"\b[nN]\s*=\s*\d[\d,]*|\b\d[\d,]*\s+(?:[a-z]+\s+)?(?:participants|subjects|students|patients|people|adults|"
    r"children|volunteers|households|schools|sites|plants|seedlings|samples|specimens|mice|rats|fish|trials|runs|"
    r"replicates|batches|loads|measurements|cells|cultures)\b",
    re.IGNORECASE,
)
_STATS = re.compile(r"\bp\s*(?:<|>|=|≤|≥)\s*0?\.\d+|\br\s*=\s*-?0?\.\d+|\b95\s*%\s*(?:CI|confidence interval)", re.IGNORECASE)
_CONTROL = re.compile(r"\b(control(?:led)? group|control condition|placebo|randomi[sz]ed|blind(?:ed)?)\b", re.IGNORECASE)


def summarize_text(text: str) -> dict:
    flat = re.sub(r"\s+", " ", text or "").strip()
    sentences = [s.strip() for s in _SENTENCE.split(flat) if len(s.strip()) > 20]
    findings = [s if len(s) <= 300 else s[:297].rsplit(" ", 1)[0] + "…" for s in sentences if _FINDING.search(s)][:3]

    def unique(matches: list[str]) -> list[str]:
        seen: list[str] = []
        for m in matches:
            m = re.sub(r"\s+", " ", m.strip())
            if m.lower() not in (s.lower() for s in seen):
                seen.append(m)
        return seen[:4]

    return {
        "findings": findings,
        "sample_sizes": unique(_SAMPLE.findall(flat)),
        "statistics": unique(_STATS.findall(flat)),
        "design_words": unique(_CONTROL.findall(flat)),
        "sentence_count": len(sentences),
    }


# ---------------------------------------------------------------- resolve -- #


def _bad(message: str, code: int = status.HTTP_422_UNPROCESSABLE_ENTITY) -> HTTPException:
    return HTTPException(code, message)


def resolve(db: Session, project: Project | None, kind: str, item_id: int | None, title: str | None, text: str | None) -> tuple[dict, dict]:
    """(what the engines get, what is stored on the message) for one attachment."""
    if kind in ("graph", "bookmark"):
        if project is None:
            raise _bad("Open the assistant from a project to ask about its graphs and bookmarks.")
        model = ProjectGraph if kind == "graph" else Bookmark
        row = db.get(model, item_id) if item_id is not None else None
        if row is None or row.project_id != project.id:
            raise _bad(f"That {kind} isn't in this project.", status.HTTP_404_NOT_FOUND)
        if kind == "graph":
            return summarize_graph(row), {"kind": "graph", "id": row.id, "title": row.title}
        note = (row.note or "").strip()
        payload = {
            "kind": "bookmark",
            "title": row.title,
            "url": row.url,
            "tags": list(row.tags or []),
            "note": note[:PASSAGE_MAX],
            "summary": summarize_text(note) if note else None,
        }
        return payload, {"kind": "bookmark", "id": row.id, "title": row.title}

    body = (text or "").strip()[:PASSAGE_MAX]
    if len(re.sub(r"\s", "", body)) < 40:
        raise _bad("Paste at least a sentence or two of the paper.")
    name = (title or "").strip()[:200] or "Pasted passage"
    payload = {"kind": "passage", "title": name, "text": body, "summary": summarize_text(body)}
    return payload, {"kind": "passage", "title": name, "text": body}
