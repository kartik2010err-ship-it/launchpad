import { useState } from "react";
import { api } from "../api/client";
import type { Answer, AnswerCritique, AnswerHistory } from "../api/types";
import { Callout, Card, Pill, formatDate, humanise } from "./ui";

/**
 * Every interview answer, grouped by the round it was asked in. Students who
 * own the project can change any answer; the text it replaces is kept, and
 * any earlier version can be put back.
 */
export default function YourAnswers({
  projectId,
  history,
  onChanged,
}: {
  projectId: number;
  history: AnswerHistory;
  onChanged: (history: AnswerHistory) => void;
}) {
  const total = history.rounds.reduce((n, round) => n + round.answers.length, 0);
  if (total === 0) return null;
  return (
    <section id="your-answers" className="stack" aria-labelledby="your-answers-title" tabIndex={-1}>
      <div>
        <h2 id="your-answers-title">Your answers ({total})</h2>
        <p className="muted mb-0">
          {history.can_edit
            ? "Change any answer whenever your project changes. Earlier versions are kept, so you can see what you changed and put one back."
            : "Only the students who own this project can change these answers."}
        </p>
      </div>
      {history.rounds.map((round) => (
        <Card key={round.number} title={`Round ${round.number}`}>
          <ol className="answer-list">
            {round.answers.map((answer) => (
              <AnswerItem
                key={answer.turn_id}
                projectId={projectId}
                answer={answer}
                canEdit={history.can_edit}
                onChanged={onChanged}
              />
            ))}
          </ol>
        </Card>
      ))}
    </section>
  );
}

function AnswerItem({
  projectId,
  answer,
  canEdit,
  onChanged,
}: {
  projectId: number;
  answer: Answer;
  canEdit: boolean;
  onChanged: (history: AnswerHistory) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(answer.answer_text);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [critique, setCritique] = useState<AnswerCritique | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const fieldId = `answer-${answer.turn_id}`;

  async function run(action: () => Promise<{ changed: boolean; critique: AnswerCritique | null; history: AnswerHistory }>, done: string) {
    setBusy(true);
    setError(null);
    try {
      const result = await action();
      setEditing(false);
      setCritique(result.critique);
      setSaved(result.changed ? done : "No changes to save.");
      onChanged(result.history);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="answer">
      <div className="answer__head">
        <h3 className="answer__question">{answer.question_text}</h3>
        <span className="answer__tags">
          {answer.dimension !== "unknown" && <Pill>{humanise(answer.dimension)}</Pill>}
          {answer.accepted === false && <Pill tone="warn">Needs more detail</Pill>}
        </span>
      </div>

      {editing ? (
        <div>
          <label className="sr-only" htmlFor={fieldId}>
            Your answer to: {answer.question_text}
          </label>
          <textarea id={fieldId} value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus />
          <div className="row mt-2">
            <button
              className="btn btn--small"
              disabled={busy || draft.trim().length === 0}
              onClick={() => run(() => api.editAnswer(projectId, answer.turn_id, draft), "Answer saved.")}
            >
              {busy ? "Saving…" : "Save answer"}
            </button>
            <button className="btn btn--quiet btn--small" onClick={() => setEditing(false)} disabled={busy}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <>
          <p className="answer__text">{answer.answer_text}</p>
          <div className="answer__meta">
            <span className="faint">
              {answer.versions.length > 0 ? "Changed" : "Answered"} {formatDate(answer.answered_at)}
            </span>
            {canEdit && (
              <button
                className="btn btn--quiet btn--small"
                onClick={() => {
                  setDraft(answer.answer_text);
                  setSaved(null);
                  setCritique(null);
                  setEditing(true);
                }}
                aria-label={`Edit your answer to: ${answer.question_text}`}
              >
                Edit
              </button>
            )}
          </div>
        </>
      )}

      {error && <Callout tone="flag">{error}</Callout>}
      {saved && !editing && (
        <p className="answer__saved" role="status">
          {saved}
        </p>
      )}
      {critique && !editing && (
        <Callout tone={critique.accepted ? "note" : "warn"} title={critique.accepted ? "Looks good" : "Could be clearer"}>
          <p className="mb-0">{critique.note}</p>
          {critique.follow_up && <p className="muted mb-0 mt-2">{critique.follow_up}</p>}
        </Callout>
      )}
      {!critique && answer.followup_note && !editing && <p className="faint answer__note">{answer.followup_note}</p>}

      {answer.versions.length > 0 && (
        <details className="answer__versions">
          <summary>
            Earlier versions ({answer.versions.length})
          </summary>
          <ol className="version-list">
            {answer.versions.map((version) => (
              <li key={version.id}>
                <p className="mb-0">{version.answer_text}</p>
                <div className="answer__meta">
                  <span className="faint">
                    Written {formatDate(version.written_at)} · replaced {formatDate(version.replaced_at)}
                  </span>
                  {canEdit && (
                    <button
                      className="btn btn--quiet btn--small"
                      disabled={busy}
                      onClick={() =>
                        run(() => api.restoreAnswer(projectId, answer.turn_id, version.id), "Earlier version restored.")
                      }
                    >
                      Restore this version
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </details>
      )}
    </li>
  );
}
