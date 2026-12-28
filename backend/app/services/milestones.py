"""Project progress: seven milestones, reached on evidence or marked by hand.

Progress is the share of milestones reached, nothing more. It is not a
quality score: the evaluation and rubric say how good the work is; this says
how far along it is.

A milestone is reached automatically only when the app already holds real
evidence for it (an interview answer that passed its check, a timeline phase
finished, a poster section written). Everything else is marked by the student
with a note saying what they did. Each rule's ``how`` text tells the student
exactly what will count.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import ActivityKind, Phase, ProjectType, TaskStatus
from app.models.progress import ProjectMilestone
from app.models.project import Project, User
from app.models.workspace import PosterDraft, TimelineTask
from app.services import activity_service, interview_bank, project_service
from app.services.poster import ENGINEERING_SECTIONS, SCIENTIFIC_SECTIONS

# The research question "competitive" band boundary used across the app.
QUESTION_SCORE_BAR = 68
POSTER_SECTION_MIN_WORDS = 20


@dataclass
class Evidence:
    """What the app can see for one milestone right now."""

    project: Project
    accepted: set[str]  # interview answers that passed their check
    question_score: int | None
    tasks: list[TimelineTask]
    poster_sections: dict[str, str]

    @property
    def engineering(self) -> bool:
        return self.project.project_type == ProjectType.ENGINEERING


@dataclass(frozen=True)
class Milestone:
    key: str
    label: str
    engineering_label: str
    description: str
    how: str  # what counts as evidence, shown to the student
    action_label: str
    action_path: str  # relative to /projects/{id}
    detect: Callable[[Evidence], str | None]  # evidence sentence, or None
    engineering_how: str | None = None  # when the evidence differs for engineering


def _accepted(keys: list[str], what: str) -> Callable[[Evidence], str | None]:
    def detect(e: Evidence) -> str | None:
        return f"The interview accepted your {what}." if set(keys) <= e.accepted else None

    return detect


def _question(e: Evidence) -> str | None:
    if e.question_score is not None and e.question_score >= QUESTION_SCORE_BAR:
        return f"Your research question scored {e.question_score}/100 in the latest evaluation."
    return None


def _hypothesis(e: Evidence) -> str | None:
    if e.engineering:
        return _accepted(["success_metric", "constraints"], "success metric and design constraints")(e)
    return _accepted(["prediction", "mechanism"], "prediction and the mechanism behind it")(e)


def _method(e: Evidence) -> str | None:
    if e.engineering:
        return _accepted(["prototype", "test_method", "comparison_metric"], "prototype, test method and comparison metric")(e)
    return _accepted(
        ["independent_variable", "dependent_variable", "measurement", "control"],
        "variables, measurement method and control",
    )(e)


def _phase_done(phase: Phase, what: str) -> Callable[[Evidence], str | None]:
    def detect(e: Evidence) -> str | None:
        relevant = [t for t in e.tasks if t.phase == phase]
        if relevant and all(t.status == TaskStatus.COMPLETE for t in relevant):
            return f"Every {what} task on your timeline is complete."
        return None

    return detect


def _poster(e: Evidence) -> str | None:
    spec = ENGINEERING_SECTIONS if e.engineering else SCIENTIFIC_SECTIONS
    keys = [key for key, *_ in spec]
    written = [k for k in keys if len((e.poster_sections.get(k) or "").split()) >= POSTER_SECTION_MIN_WORDS]
    if keys and len(written) == len(keys):
        return f"All {len(keys)} poster sections have a written draft."
    return None


MILESTONES: list[Milestone] = [
    Milestone(
        "question", "Research question", "Problem statement",
        "A focused, testable question you can defend.",
        f"Completes when the latest evaluation scores your question {QUESTION_SCORE_BAR} or higher.",
        "Refine your question", "refine", _question,
    ),
    Milestone(
        "background_research", "Background research", "Background research",
        "You know what is already known, and from which sources.",
        "Completes when the interview accepts your answer about prior work: name specific sources and what they found.",
        "Answer the prior-work question", "interview",
        _accepted(["prior_work"], "description of prior work"),
    ),
    Milestone(
        "hypothesis", "Hypothesis", "Design criteria",
        "What you expect to happen, and why.",
        "Completes when the interview accepts your prediction and the mechanism behind it.",
        "Answer the hypothesis questions", "interview", _hypothesis,
        "Completes when the interview accepts your success metric and design constraints.",
    ),
    Milestone(
        "method", "Method", "Method",
        "How you will run a fair test.",
        "Completes when the interview accepts your variables, measurement method and control.",
        "Answer the method questions", "interview", _method,
        "Completes when the interview accepts your prototype, test method and comparison metric.",
    ),
    Milestone(
        "data", "Data collected", "Testing data collected",
        "Your experiment or tests are done and recorded.",
        "Completes when every experimentation task on your timeline is marked complete.",
        "Log results in your notebook", "notebook",
        _phase_done(Phase.EXPERIMENTATION, "experimentation"),
    ),
    Milestone(
        "analysis", "Analysis", "Analysis",
        "You have worked out what your data shows.",
        "Completes when every analysis task on your timeline is marked complete.",
        "Open your timeline", "timeline",
        _phase_done(Phase.ANALYSIS, "analysis"),
    ),
    Milestone(
        "poster", "Poster", "Poster",
        "Every poster section has a real draft.",
        f"Completes when every section in your poster plan has at least {POSTER_SECTION_MIN_WORDS} words.",
        "Draft your poster", "poster", _poster,
    ),
]
BY_KEY = {m.key: m for m in MILESTONES}


class MilestoneError(ValueError):
    """A request that cannot be applied, with a message for the student."""


def _gather(db: Session, project: Project) -> Evidence:
    signals = project_service.signals_for(project)
    answered = [t.question_key for t in project.interview_turns if (t.answer_text or "").strip()]
    accepted = {c.question_key for c in interview_bank.critique_answers(signals, answered) if c.accepted}
    evaluation = project_service.latest_evaluation(db, project.id)
    question_score = None
    if evaluation:
        scores = {d["key"]: d["score"] for d in (evaluation.dimensions or [])}
        question_score = scores.get("research_question")
    tasks = list(db.scalars(select(TimelineTask).where(TimelineTask.project_id == project.id)))
    draft = db.scalar(select(PosterDraft).where(PosterDraft.project_id == project.id))
    return Evidence(project, accepted, question_score, tasks, (draft.sections if draft else {}) or {})


def _rows(db: Session, project_id: int) -> dict[str, ProjectMilestone]:
    rows = db.scalars(select(ProjectMilestone).where(ProjectMilestone.project_id == project_id))
    return {row.key: row for row in rows}


def refresh(db: Session, project: Project) -> dict[str, ProjectMilestone]:
    """Record any milestone whose evidence has newly appeared."""

    rows = _rows(db, project.id)
    pending = [m for m in MILESTONES if m.key not in rows]
    if not pending:
        return rows
    evidence = _gather(db, project)
    added = False
    for milestone in pending:
        found = milestone.detect(evidence)
        if found:
            row = ProjectMilestone(project_id=project.id, key=milestone.key, source="auto", evidence=found)
            db.add(row)
            rows[milestone.key] = row
            added = True
            activity_service.record(
                db, project=project, actor=None, action="milestone_reached",
                summary=f"Reached the {milestone.label.lower()} milestone", kind=ActivityKind.MILESTONE,
            )
    if added:
        db.commit()
    return rows


def summary(db: Session, project: Project, can_edit: bool) -> dict:
    rows = refresh(db, project)
    engineering = project.project_type == ProjectType.ENGINEERING
    items = []
    for m in MILESTONES:
        row = rows.get(m.key)
        items.append(
            {
                "key": m.key,
                "label": m.engineering_label if engineering else m.label,
                "description": m.description,
                "how": (m.engineering_how or m.how) if engineering else m.how,
                "action_label": m.action_label,
                "action_path": m.action_path,
                "done": row is not None,
                "source": row.source if row else None,
                "evidence": row.evidence if row else None,
                "note": row.note if row else None,
                "completed_at": row.completed_at if row else None,
            }
        )
    done = sum(1 for item in items if item["done"])
    upcoming = next((item for item in items if not item["done"]), None)
    return {
        "percent": round(100 * done / len(items)),
        "completed": done,
        "total": len(items),
        "next": upcoming,
        "milestones": items,
        "can_edit": can_edit,
    }


def mark_done(db: Session, project: Project, user: User, key: str, note: str) -> None:
    milestone = BY_KEY.get(key)
    if milestone is None:
        raise MilestoneError("That milestone does not exist.")
    if key in _rows(db, project.id):
        raise MilestoneError("That milestone is already complete.")
    db.add(ProjectMilestone(project_id=project.id, key=key, source="manual", note=note, completed_by_id=user.id))
    activity_service.record(
        db, project=project, actor=user, action="milestone_reached",
        summary=f"{user.name} marked the {milestone.label.lower()} milestone complete",
        kind=ActivityKind.MILESTONE,
    )
    db.commit()


def undo(db: Session, project: Project, key: str) -> None:
    row = _rows(db, project.id).get(key)
    if row is None:
        raise MilestoneError("That milestone is not complete.")
    if row.source != "manual":
        raise MilestoneError("This milestone was completed from your work in the app, so it can't be undone here.")
    db.delete(row)
    db.commit()
