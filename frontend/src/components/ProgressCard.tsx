import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { MilestoneItem, ProjectProgress } from "../api/types";
import { Callout, Card, ErrorNote, Loading, formatDate } from "./ui";
import { useAsync } from "../api/useAsync";

/** The project's progress: seven milestones, the percent reached, and the
 *  next step. Milestones complete on evidence the app already has, or when
 *  the student marks them with a note. */
export default function ProgressCard({ projectId }: { projectId: number }) {
  const progress = useAsync(() => api.progress(projectId), [projectId]);

  if (progress.loading && !progress.data) return <Loading what="Checking your progress" />;
  if (progress.error) return <ErrorNote message={progress.error} />;
  if (!progress.data) return null;

  return <ProgressView projectId={projectId} data={progress.data} onChange={progress.setData} />;
}

function ProgressView({
  projectId,
  data,
  onChange,
}: {
  projectId: number;
  data: ProjectProgress;
  onChange: (next: ProjectProgress) => void;
}) {
  const next = data.next;
  return (
    <Card
      title="Project progress"
      aside={
        <span className="num muted">
          {data.completed} of {data.total} milestones
        </span>
      }
    >
      <div className="progress-head">
        <span className="progress-head__percent num">{data.percent}%</span>
        <div
          className="milestone-bar"
          role="progressbar"
          aria-label="Project progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={data.percent}
          aria-valuetext={`${data.percent}%, ${data.completed} of ${data.total} milestones`}
        >
          {data.milestones.map((m) => (
            <span key={m.key} className={`milestone-bar__step${m.done ? " is-done" : ""}`} title={m.label} />
          ))}
        </div>
      </div>

      {next ? (
        <div className="progress-next">
          <div>
            <div className="faint">Next step</div>
            <div className="progress-next__title">{next.label}</div>
            <div className="faint">{next.how}</div>
          </div>
          {data.can_edit && (
            <Link className="btn btn--small" to={`/projects/${projectId}/${next.action_path}`}>
              {next.action_label}
            </Link>
          )}
        </div>
      ) : (
        <Callout tone="note" title="Every milestone reached">
          Practise with the mock judge before the fair.
        </Callout>
      )}

      <ol className="milestone-list">
        {data.milestones.map((m) => (
          <MilestoneRow key={m.key} projectId={projectId} milestone={m} canEdit={data.can_edit} onChange={onChange} />
        ))}
      </ol>
    </Card>
  );
}

function MilestoneRow({
  projectId,
  milestone: m,
  canEdit,
  onChange,
}: {
  projectId: number;
  milestone: MilestoneItem;
  canEdit: boolean;
  onChange: (next: ProjectProgress) => void;
}) {
  const [marking, setMarking] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<ProjectProgress>) {
    setBusy(true);
    setError(null);
    try {
      onChange(await action());
      setMarking(false);
      setNote("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    run(() => api.completeMilestone(projectId, m.key, note));
  }

  return (
    <li className={`milestone${m.done ? " is-done" : ""}`}>
      <span className="milestone__mark" aria-hidden="true">
        {m.done ? "✓" : ""}
      </span>
      <div className="milestone__body">
        <div className="milestone__title">
          {m.label}
          <span className="sr-only">{m.done ? " (done)" : " (not done yet)"}</span>
        </div>
        {m.done ? (
          <div className="faint">
            {m.source === "auto" ? m.evidence : `You marked this done: “${m.note}”`}
            {m.completed_at && <> · {formatDate(m.completed_at)}</>}
          </div>
        ) : (
          <div className="faint">{m.how}</div>
        )}

        {marking && (
          <form className="milestone__form" onSubmit={submit}>
            <label className="field">
              <span className="field__label">What did you finish?</span>
              <textarea
                value={note}
                onChange={(e) => setNote(e.target.value)}
                maxLength={1000}
                rows={2}
                required
                autoFocus
              />
            </label>
            <div className="row">
              <button type="submit" className="btn btn--small" disabled={busy || note.trim().length < 3}>
                {busy ? "Saving…" : "Mark as done"}
              </button>
              <button type="button" className="btn btn--quiet btn--small" onClick={() => setMarking(false)}>
                Cancel
              </button>
            </div>
          </form>
        )}
        {error && <Callout tone="flag">{error}</Callout>}
      </div>

      {canEdit && !marking && (
        <div className="milestone__actions">
          {!m.done && (
            <button
              type="button"
              className="btn btn--quiet btn--small"
              aria-label={`Mark ${m.label} done`}
              onClick={() => setMarking(true)}
            >
              Mark done
            </button>
          )}
          {m.done && m.source === "manual" && (
            <button
              type="button"
              className="btn btn--quiet btn--small"
              disabled={busy}
              aria-label={`Undo ${m.label}`}
              onClick={() => run(() => api.undoMilestone(projectId, m.key))}
            >
              Undo
            </button>
          )}
        </div>
      )}
    </li>
  );
}
