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


def _incomplete_beta(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta I_x(a, b), by continued fraction (Numerical Recipes 6.4)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    if x > (a + 1) / (a + b + 2):
        return 1.0 - _incomplete_beta(b, a, 1.0 - x)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)) / a
    tiny = 1e-300
    c, d = 1.0, 1.0 - (a + b) * x / (a + 1)
    d = 1.0 / (d if abs(d) > tiny else tiny)
    result = d
    for m in range(1, 300):
        for numerator in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1.0 + numerator * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + numerator / c
            c = c if abs(c) > tiny else tiny
            result *= c * d
        if abs(c * d - 1.0) < 1e-12:
            break
    return front * result


def welch_test(a: dict, b: dict) -> dict | None:
    """Welch's two-sample t-test from each group's mean, SD and n. Two-sided p.
    None when either group has fewer than 2 readings or neither group varies."""
    if a["n"] < 2 or b["n"] < 2 or a["sd"] is None or b["sd"] is None:
        return None
    va, vb = a["sd"] ** 2 / a["n"], b["sd"] ** 2 / b["n"]
    if va + vb == 0:
        return None
    t = (a["mean"] - b["mean"]) / math.sqrt(va + vb)
    df = (va + vb) ** 2 / ((va**2 / (a["n"] - 1) if va else 0.0) + (vb**2 / (b["n"] - 1) if vb else 0.0))
    p = _incomplete_beta(df / 2, 0.5, df / (df + t * t))
    return {"t": t, "df": df, "p": min(1.0, max(0.0, p))}


def _stands_apart(groups: OrderedDict[str, list[float]], overall_range: float) -> list[dict]:
    """In a group of 3 or more, a reading far from the rest of its own group: at
    least 3 times the spread of the others away from their median, and a visible
    share (15%) of the whole graph's range. Works for the small groups students
    actually have, where a 1.5 x IQR rule can't flag anything."""
    found = []
    if overall_range <= 0:
        return found
    for x, vals in groups.items():
        if len(vals) < 3:
            continue
        best = None
        for i, v in enumerate(vals):
            rest = vals[:i] + vals[i + 1:]
            gap = abs(v - median(rest))
            if gap >= 3 * (max(rest) - min(rest)) and gap >= 0.15 * overall_range:
                if best is None or gap > best[0]:
                    best = (gap, i)
        if best is not None:
            i = best[1]
            rest = vals[:i] + vals[i + 1:]
            found.append({"x": x, "value": vals[i], "others": rest[:6], "mean_with": mean(vals), "mean_without": mean(rest)})
    return found


def _outliers(points: list[tuple[str, float]], groups: OrderedDict[str, list[float]]) -> list[dict]:
    """Readings that stand apart from their own group (see _stands_apart), plus
    readings unusually far from their group's mean across the whole graph: beyond
    1.5 x IQR of those distances (needs at least 5 readings). Judging each reading
    against its own group stops a genuinely different group from being flagged as
    a set of outliers."""
    values_all = [v for _, v in points]
    found = _stands_apart(groups, max(values_all) - min(values_all)) if values_all else []
    if len(points) >= 5:
        group_means = {x: mean(vals) for x, vals in groups.items()}
        residuals = sorted(v - group_means[x] for x, v in points)
        half = len(residuals) // 2
        q1 = median(residuals[:half])
        q3 = median(residuals[half + (len(residuals) % 2):])
        spread = q3 - q1
        if spread > 0:
            low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
            seen = {(o["x"], o["value"]) for o in found}
            for x, v in points:
                r = v - group_means[x]
                if (r < low or r > high) and (x, v) not in seen:
                    seen.add((x, v))
                    vals = list(groups[x])
                    vals.remove(v)
                    found.append({
                        "x": x, "value": v, "others": vals[:6], "mean_with": group_means[x],
                        "mean_without": mean(vals) if vals else None,
                    })
    return found[:5]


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
                "outliers": _outliers(points, groups),
                # Only for exactly two groups: with more, comparing the highest with the
                # lowest overstates the difference, and the test to use is different.
                "comparison": (
                    dict(welch_test(highest, lowest), a=highest["x"], b=lowest["x"], test="welch")
                    if len(stats) == 2 and welch_test(highest, lowest) is not None
                    else None
                ),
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
