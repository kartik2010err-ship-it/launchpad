// "This week", the project dashboard, in the Poster style. Same sections as
// pages/ThisWeek.tsx: the question, milestone progress, the next deadline,
// risks, blockers, this week's tasks and the mentor thread.

import MoleculeCanvas from "../MoleculeCanvas";
import AppShell from "./AppShell";
import { BLOCKED, MENTOR, MILESTONES, PROJECT, RISK, TASKS } from "./sample";
import "./screens.css";

export function MockNote() {
  return <p className="ap-mock">Sample project for this mockup. The milestones are the real ones.</p>;
}

export function ProgressSummary() {
  const done = MILESTONES.map((m) => m.done);
  const count = done.filter(Boolean).length;
  const next = MILESTONES.findIndex((m) => !m.done);
  return (
    <section className="ap-card ap-progress" aria-labelledby="progress-title">
      <div className="ap-card__head">
        <h2 id="progress-title">Milestones</h2>
        <a className="ap-btn ap-btn--quiet ap-btn--small" href="#progress">
          All milestones
        </a>
      </div>
      <div className="ap-progress__stage">
        <MoleculeCanvas
          className="ap-progress__molecule"
          variant="progress"
          done={done}
          next={next}
          labels={MILESTONES.map((m) => `${m.label}${m.done ? " · done" : ""}`)}
          onPick={() => (window.location.hash = "progress")}
          label={`Project molecule: ${count} of ${MILESTONES.length} milestones built`}
        />
        <p className="ap-progress__count num" aria-hidden="true">
          <strong>{count}</strong>
          <span>of {MILESTONES.length}</span>
        </p>
      </div>
      <div
        className="ap-segments"
        role="progressbar"
        aria-label="Milestones complete"
        aria-valuemin={0}
        aria-valuemax={MILESTONES.length}
        aria-valuenow={count}
        aria-valuetext={`${count} of ${MILESTONES.length} milestones`}
      >
        {MILESTONES.map((m, i) => (
          <span key={m.key} className={m.done ? "is-done" : i === next ? "is-next" : ""} title={m.label} />
        ))}
      </div>
      {next >= 0 && (
        <div className="ap-next">
          <p className="ap-next__label">Next: {MILESTONES[next].label}</p>
          <p className="muted">{MILESTONES[next].what}</p>
          <a className="ap-btn ap-btn--primary ap-btn--small" href="#progress">
            {MILESTONES[next].action}
          </a>
        </div>
      )}
    </section>
  );
}

export default function Dashboard() {
  return (
    <AppShell screen="dashboard">
      <MockNote />
      <header className="ap-head">
        <p className="muted">This week</p>
        <h1>{PROJECT.title}</h1>
      </header>

      <section className="ap-question" aria-label="Research question">
        <q>{PROJECT.question}</q>
        <div className="ap-question__meta">
          <span className="ap-pill ap-pill--yellow">{PROJECT.stage}</span>
          <span className="ap-pill">{PROJECT.category}</span>
          <span className="ap-pill">{PROJECT.type}</span>
          <span className="ap-pill">Version {PROJECT.version}</span>
        </div>
      </section>

      <div className="ap-dash">
        <div className="ap-dash__main">
          <div className="ap-callout ap-callout--warn">
            <h2>Worth acting on now</h2>
            <p>{RISK}</p>
          </div>
          <div className="ap-callout ap-callout--flag">
            <h2>Blocked</h2>
            <ul>
              {BLOCKED.map((b) => (
                <li key={b.title}>
                  {b.title}: {b.note}
                </li>
              ))}
            </ul>
          </div>

          <section className="ap-card" aria-labelledby="tasks-title">
            <div className="ap-card__head">
              <h2 id="tasks-title">Do these this week</h2>
              <a className="ap-btn ap-btn--quiet ap-btn--small" aria-disabled="true">
                Full timeline
              </a>
            </div>
            <ol className="ap-tasks">
              {TASKS.map((task) => (
                <li key={task.title}>
                  <span className="ap-check" aria-hidden="true" />
                  <div>
                    <h3>{task.title}</h3>
                    <p className="muted">{task.detail}</p>
                    <div className="ap-tasks__meta">
                      <span className={`ap-pill ap-pill--${task.tone}`}>{task.priority}</span>
                      <span className={`ap-pill ap-pill--${task.sourceTone}`}>{task.source}</span>
                      <span className="muted num">
                        due {task.due} · {task.hours}h
                      </span>
                    </div>
                  </div>
                </li>
              ))}
            </ol>
          </section>

          <section className="ap-card" aria-labelledby="mentor-title">
            <div className="ap-card__head">
              <h2 id="mentor-title">Mentor thread</h2>
            </div>
            <div className="ap-comment">
              <span className="ap-avatar" aria-hidden="true">
                MA
              </span>
              <div>
                <p>
                  <strong>{MENTOR.name}</strong> <span className="muted">· {MENTOR.role} · {MENTOR.when}</span>
                </p>
                <p>{MENTOR.text}</p>
              </div>
            </div>
            <label className="ap-field">
              <span>Reply</span>
              <textarea id="mentor-reply" rows={2} placeholder="Write a reply" />
            </label>
          </section>
        </div>

        <div className="ap-dash__side">
          <ProgressSummary />
          <section className="ap-card ap-deadline" aria-label="Next deadline">
            <p className="muted">Next deadline · {PROJECT.deadline}</p>
            <p className="ap-deadline__big num">
              {PROJECT.daysLeft}
              <span> days left</span>
            </p>
            <div className="ap-meter" role="img" aria-label={`${PROJECT.tasksDone}% of tasks done`}>
              <span style={{ width: `${PROJECT.tasksDone}%` }} />
            </div>
            <p className="muted num">{PROJECT.tasksDone}% of tasks done</p>
          </section>
        </div>
      </div>
    </AppShell>
  );
}
