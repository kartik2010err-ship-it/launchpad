import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { MilestoneItem, ProjectProgress } from "../api/types";
import { Callout, ErrorNote, Loading, formatDate } from "./ui";
import { useAsync } from "../api/useAsync";
import Molecule from "../poster/Molecule";

/** The project's progress as a molecule: seven milestones, one atom each,
 *  the percent reached, and the next step. Milestones complete on evidence the app already has, or when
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
  const [celebrating, setCelebrating] = useState<number | null>(null);
  const done = data.milestones.map((m) => m.done);
  const nextIndex = next ? data.milestones.findIndex((m) => m.key === next.key) : -1;
  // The molecule has one atom per milestone. If the server ever sends a
  // different number, the plain bar stands in rather than a wrong picture.
  const fitsMolecule = data.milestones.length === 7;

  // A milestone the student just finished gets its moment.
  const handleChange = (updated: ProjectProgress) => {
    const newly = updated.milestones.findIndex((m, i) => m.done && !data.milestones[i]?.done);
    onChange(updated);
    if (newly >= 0 && fitsMolecule) setCelebrating(newly);
  };

  return (
    <section className="progress" aria-labelledby="progress-title">
      <div className="progress__stage">
        {fitsMolecule ? (
          <Molecule
            className="progress__molecule"
            variant="progress"
            done={done}
            next={nextIndex >= 0 ? nextIndex : null}
            labels={data.milestones.map((m, i) => `${m.label}${m.done ? " · done" : i === nextIndex ? " · next" : ""}`)}
            label={`Project molecule: ${data.completed} of ${data.total} milestones built. Solid atoms are done, outlined ones are not built yet${next ? `, and the ringed atom is next: ${next.label}` : ""}.`}
          />
        ) : (
          <div
            className="milestone-bar"
            role="progressbar"
            aria-label="Project progress"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={data.percent}
          >
            {data.milestones.map((m) => (
              <span key={m.key} className={`milestone-bar__step${m.done ? " is-done" : ""}`} title={m.label} />
            ))}
          </div>
        )}
        {fitsMolecule && (
          <div className="progress__legend" aria-hidden="true">
            <span><i className="is-done" /> Built</span>
            <span><i className="is-next" /> Next</span>
            <span><i /> Not yet</span>
          </div>
        )}
      </div>

      <div className="progress__side">
        <p className="progress__kicker">Project progress</p>
        <h2 id="progress-title" className="progress__title">
          <span className="num">{data.completed}</span> of {data.total} milestones built
        </h2>
        <div
          className="progress__meter"
          role="progressbar"
          aria-label="Project progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={data.percent}
          aria-valuetext={`${data.percent}%, ${data.completed} of ${data.total} milestones`}
        >
          <span style={{ width: `${data.percent}%` }} />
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
          {data.milestones.map((m, i) => (
            <MilestoneRow
              key={m.key}
              projectId={projectId}
              milestone={m}
              isNext={i === nextIndex}
              canEdit={data.can_edit}
              onChange={handleChange}
            />
          ))}
        </ol>
      </div>

      {celebrating !== null && (
        <Celebration
          data={data}
          index={celebrating}
          onClose={() => setCelebrating(null)}
        />
      )}
    </section>
  );
}

/** Full yellow, over everything: a milestone is worth stopping for. */
function Celebration({ data, index, onClose }: { data: ProjectProgress; index: number; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const milestone = data.milestones[index];
  // The scene starts with this atom still unbuilt, then builds it.
  const before = data.milestones.map((m, i) => (i === index ? false : m.done));
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab") {
        e.preventDefault(); // one control: keep focus on it
        closeRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      previous?.focus?.();
    };
  }, [onClose]);
  return (
    <div className="celebrate" role="dialog" aria-modal="true" aria-labelledby="celebrate-title">
      <Molecule
        className="celebrate__molecule"
        variant="celebrate"
        done={before}
        onReady={(h) => window.setTimeout(() => h.celebrate(index), 350)}
        label={`The ${milestone.label} atom joins your molecule`}
      />
      <div className="celebrate__text">
        <p className="celebrate__kicker num">
          {data.completed} of {data.total} built
        </p>
        <h2 id="celebrate-title">{milestone.label}: done.</h2>
        <p>
          {data.next
            ? `Next up: ${data.next.label}. ${data.next.how}`
            : "Every milestone is built. Go and practise for the judges."}
        </p>
        <button ref={closeRef} type="button" className="btn btn--ink" onClick={onClose}>
          Keep going
        </button>
      </div>
    </div>
  );
}

function MilestoneRow({
  projectId,
  milestone: m,
  isNext,
  canEdit,
  onChange,
}: {
  projectId: number;
  milestone: MilestoneItem;
  isNext: boolean;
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
    <li className={`milestone${m.done ? " is-done" : ""}${isNext ? " is-next" : ""}`}>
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
