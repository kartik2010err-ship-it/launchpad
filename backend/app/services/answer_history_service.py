"""Editing interview answers without losing anything.

The current answer lives on the ``InterviewTurn``. Whenever it changes, the text
it replaced is kept as an ``InterviewAnswerVersion`` so the student can see what
they changed and put an earlier version back. Restoring is just another edit, so
it is kept in the history too: nothing is ever deleted here.

Every change also stamps ``project.inputs_changed_at``. Things generated from the
answers and stored (the evaluation, which includes the rules and safety check,
and the research plan) are "out of date" when they were made before that. They
are never regenerated behind the student's back; the student presses Update.
Everything else that reads answers (the assistant, poster plan, judge questions,
templates, milestones) reads them fresh on every request.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.project import InterviewAnswerVersion, InterviewTurn, Project, QuestionRevision, utcnow
from app.models.workspace import Evaluation, ResearchPlan
from app.services import interview_bank
from app.services import project_service

# Turns asked before rounds were recorded are grouped by when they were asked:
# one batch is written in a single request, so its turns are milliseconds apart.
_LEGACY_ROUND_GAP = timedelta(seconds=5)


class AnswerError(Exception):
    pass


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- #
# Rounds
# --------------------------------------------------------------------------- #


def rounds(turns: list[InterviewTurn]) -> dict[int, int]:
    """turn id -> round number, counting from 1."""

    out: dict[int, int] = {}
    legacy = sorted(
        (t for t in turns if t.round_number is None and t.id is not None),
        key=lambda t: (_aware(t.asked_at) or datetime.min.replace(tzinfo=timezone.utc), t.id),
    )
    number, previous = 0, None
    for turn in legacy:
        asked = _aware(turn.asked_at)
        if previous is None or asked is None or asked - previous > _LEGACY_ROUND_GAP:
            number += 1
        out[turn.id] = number
        previous = asked
    for turn in turns:
        if turn.round_number is not None and turn.id is not None:
            out[turn.id] = turn.round_number
    return out


def next_round(project: Project) -> int:
    return max(rounds(list(project.interview_turns)).values(), default=0) + 1


# --------------------------------------------------------------------------- #
# Changing answers
# --------------------------------------------------------------------------- #


def mark_inputs_changed(project: Project, when: datetime | None = None) -> None:
    project.inputs_changed_at = when or utcnow()


def set_answer(db: Session, project: Project, turn: InterviewTurn, text: str) -> bool:
    """Save ``text`` as the turn's answer, keeping the one it replaces.

    Returns False, changing nothing, when the text is the same as now."""

    text = text.strip()
    if (turn.answer_text or "").strip() == text:
        return False
    now = utcnow()
    if (turn.answer_text or "").strip():
        db.add(InterviewAnswerVersion(
            turn_id=turn.id,
            project_id=project.id,
            answer_text=turn.answer_text,
            written_at=turn.answered_at,
            replaced_at=now,
        ))
    turn.answer_text = text
    turn.answered_at = now
    mark_inputs_changed(project, now)
    db.flush()
    return True


def _turn(project: Project, turn_id: int) -> InterviewTurn:
    turn = next((t for t in project.interview_turns if t.id == turn_id), None)
    if turn is None:
        raise AnswerError("That question isn't part of this project's interview.")
    if not (turn.answer_text or "").strip():
        raise AnswerError("That question hasn't been answered yet. Answer it in the interview first.")
    return turn


def _critique(db: Session, project: Project, turn: InterviewTurn) -> dict | None:
    """What the interview thinks of the new answer, the same check it runs on
    a first answer. Questions outside the built-in bank have no check."""

    signals = project_service.signals_for(project)
    found = interview_bank.critique_answers(signals, [turn.question_key])
    if not found:
        return None
    critique = found[0]
    turn.followup_note = critique.follow_up or critique.note
    return critique.model_dump()


def edit(db: Session, project: Project, turn_id: int, text: str) -> dict:
    turn = _turn(project, turn_id)
    if not text.strip():
        raise AnswerError("An answer can't be empty. If you don't know yet, say so in a few words.")
    changed = set_answer(db, project, turn, text)
    critique = _critique(db, project, turn) if changed else None
    db.flush()
    return {"changed": changed, "critique": critique}


def restore(db: Session, project: Project, turn_id: int, version_id: int) -> dict:
    turn = _turn(project, turn_id)
    version = db.get(InterviewAnswerVersion, version_id)
    if version is None or version.turn_id != turn.id:
        raise AnswerError("That earlier version isn't one of this answer's versions.")
    return edit(db, project, turn_id, version.answer_text)


# --------------------------------------------------------------------------- #
# What is out of date
# --------------------------------------------------------------------------- #


def _latest(db: Session, model, project_id: int):
    return db.scalar(
        select(model).where(model.project_id == project_id).order_by(model.created_at.desc(), model.id.desc())
    )


def _changes_since(db: Session, project: Project, since: datetime) -> list[str]:
    changes: list[str] = []
    for turn in project.interview_turns:
        answered = _aware(turn.answered_at)
        if not answered or answered <= since:
            continue
        edited = any(_aware(v.replaced_at) > since for v in turn.versions)
        changes.append(f"{'Changed your answer to' if edited else 'Answered'} “{turn.question_text}”")
    revised = db.scalar(
        select(QuestionRevision.id).where(
            QuestionRevision.project_id == project.id, QuestionRevision.created_at > since
        ).limit(1)
    )
    if revised:
        changes.append("Changed your research question")
    if not changes:
        changes.append("Changed your project details")
    return changes


def freshness(db: Session, project: Project) -> list[dict]:
    """The stored things built from the answers, and whether each is out of date."""

    changed = _aware(project.inputs_changed_at)
    items = []
    for key, label, model, page in (
        ("evaluation", "Question evaluation, including the rules and safety check", Evaluation, "analysis"),
        ("research_plan", "Research plan", ResearchPlan, "plan"),
    ):
        row = _latest(db, model, project.id)
        if row is None:
            continue
        made = _aware(row.created_at)
        stale = bool(changed and made and changed > made)
        items.append({
            "key": key,
            "label": label,
            "page": page,
            "made_at": row.created_at,
            "out_of_date": stale,
            "changes": _changes_since(db, project, made) if stale else [],
        })
    return items


def update_outdated(db: Session, project: Project) -> list[str]:
    """Re-run what is out of date. The earlier evaluation and plan are kept:
    each run adds a new one, so score history still shows the old result."""

    updated = []
    for item in freshness(db, project):
        if not item["out_of_date"]:
            continue
        if item["key"] == "evaluation":
            project_service.evaluate(db, project)
        elif item["key"] == "research_plan":
            project_service.build_plan(db, project)
        updated.append(item["key"])
    db.flush()
    return updated


# --------------------------------------------------------------------------- #
# Reading
# --------------------------------------------------------------------------- #


def history(db: Session, project: Project, can_edit: bool) -> dict:
    numbers = rounds(list(project.interview_turns))
    accepted = {}
    answered_keys = [t.question_key for t in project.interview_turns if (t.answer_text or "").strip()]
    if answered_keys:
        signals = project_service.signals_for(project)
        accepted = {c.question_key: c.accepted for c in interview_bank.critique_answers(signals, answered_keys)}

    grouped: dict[int, list[dict]] = {}
    for turn in project.interview_turns:
        if not (turn.answer_text or "").strip():
            continue
        grouped.setdefault(numbers.get(turn.id, 1), []).append({
            "turn_id": turn.id,
            "question_key": turn.question_key,
            "question_text": turn.question_text,
            "dimension": turn.dimension,
            "answer_text": turn.answer_text,
            "answered_at": turn.answered_at,
            "followup_note": turn.followup_note,
            "accepted": accepted.get(turn.question_key),
            "versions": [
                {"id": v.id, "answer_text": v.answer_text, "written_at": v.written_at, "replaced_at": v.replaced_at}
                for v in reversed(turn.versions)
            ],
        })
    return {
        "can_edit": can_edit,
        "rounds": [{"number": n, "answers": grouped[n]} for n in sorted(grouped)],
        "outdated": freshness(db, project),
    }
