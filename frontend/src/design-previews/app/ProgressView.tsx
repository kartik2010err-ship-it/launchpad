// The 3D progress object at full size, beside the milestone list. Finishing
// a milestone (here: the mark-done form, which needs a note, as in the real
// app) opens the full-yellow celebration.

import { useEffect, useRef, useState } from "react";
import MoleculeCanvas from "../MoleculeCanvas";
import type { MoleculeHandle } from "../scenes/molecule";
import AppShell from "./AppShell";
import { MockNote } from "./Dashboard";
import { MILESTONES } from "./sample";
import "./screens.css";

function Celebration({ index, done, onClose }: { index: number; done: boolean[]; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const count = done.filter(Boolean).length;
  const next = done.findIndex((d) => !d);
  // The scene starts with this milestone still unbuilt, then builds it.
  const before = done.map((d, i) => (i === index ? false : d));
  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="ap-celebrate" role="dialog" aria-modal="true" aria-labelledby="celebrate-title">
      <MoleculeCanvas
        className="ap-celebrate__molecule"
        variant="celebrate"
        done={before}
        onReady={(h) => setTimeout(() => h.celebrate(index), 350)}
        label={`The ${MILESTONES[index].label} atom joins your molecule`}
      />
      <div className="ap-celebrate__text">
        <p className="ap-celebrate__kicker num">
          {count} of {MILESTONES.length} built
        </p>
        <h2 id="celebrate-title">{MILESTONES[index].label}: done.</h2>
        <p>{next >= 0 ? `Next up: ${MILESTONES[next].label}. ${MILESTONES[next].what}` : "Every milestone is built. Go and practise for the judges."}</p>
        <button ref={closeRef} type="button" className="ap-btn ap-btn--ink" onClick={onClose}>
          Keep going
        </button>
      </div>
    </div>
  );
}

export default function ProgressView() {
  const [done, setDone] = useState(() => MILESTONES.map((m) => m.done));
  const [selected, setSelected] = useState(() => MILESTONES.findIndex((m) => !m.done));
  const [note, setNote] = useState("");
  const [celebrating, setCelebrating] = useState<number | null>(null);
  const handle = useRef<MoleculeHandle | null>(null);
  const next = done.findIndex((d) => !d);
  const count = done.filter(Boolean).length;

  const markDone = (i: number) => {
    const updated = done.map((d, j) => d || j === i);
    setDone(updated);
    setNote("");
    setCelebrating(i);
    const following = updated.findIndex((d) => !d);
    setSelected(following >= 0 ? following : i);
  };

  // Lets the harness show the celebration directly (#progress-celebrate).
  useEffect(() => {
    const auto = () => window.location.hash === "#celebrate" && next >= 0 && markDone(next);
    auto();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AppShell screen="progress">
      <MockNote />
      <header className="ap-head">
        <p className="muted">Progress</p>
        <h1>
          Your molecule: <span className="num">{count}</span> of {MILESTONES.length} built
        </h1>
      </header>

      <div className="ap-prog">
        <section className="ap-prog__stage" aria-label="Project molecule">
          <MoleculeCanvas
            className="ap-prog__molecule"
            variant="progress"
            done={done}
            next={next >= 0 ? next : null}
            handleRef={handle}
            labels={MILESTONES.map((m, i) => `${m.label}${done[i] ? " · done" : i === next ? " · next" : ""}`)}
            onPick={(i) => setSelected(i)}
            label={`Project molecule: ${count} of ${MILESTONES.length} milestones built. Solid atoms are done; outlined ones are not built yet.`}
          />
          <p className="ap-prog__hint">Drag to turn it. Hover or tap an atom.</p>
          <div className="ap-prog__legend" aria-hidden="true">
            <span>
              <i className="is-done" /> Built
            </span>
            <span>
              <i className="is-next" /> Next
            </span>
            <span>
              <i /> Not yet
            </span>
          </div>
        </section>

        <ol className="ap-milestones" aria-label="Milestones">
          {MILESTONES.map((m, i) => {
            const isOpen = selected === i;
            const state = done[i] ? "done" : i === next ? "next" : "todo";
            return (
              <li key={m.key} className={`ap-ms is-${state}${isOpen ? " is-open" : ""}`}>
                <button type="button" className="ap-ms__row" aria-expanded={isOpen} onClick={() => setSelected(isOpen ? -1 : i)}>
                  <span className="ap-ms__dot num" aria-hidden="true">
                    {i + 1}
                  </span>
                  <span className="ap-ms__label">{m.label}</span>
                  <span className={`ap-pill ${state === "done" ? "ap-pill--ok" : state === "next" ? "ap-pill--yellow" : ""}`}>
                    {state === "done" ? "Done" : state === "next" ? "Next" : "Not yet"}
                  </span>
                </button>
                {isOpen && (
                  <div className="ap-ms__body">
                    <p>{m.what}</p>
                    <p className="muted">{m.rule}</p>
                    {done[i] ? (
                      <p className="muted">{m.when ? `Completed automatically on ${m.when}.` : "Marked done just now."}</p>
                    ) : (
                      <form
                        className="ap-ms__form"
                        onSubmit={(e) => {
                          e.preventDefault();
                          if (note.trim().length >= 3) markDone(i);
                        }}
                      >
                        <a className="ap-btn ap-btn--primary ap-btn--small" aria-disabled="true">
                          {m.action}
                        </a>
                        <label className="ap-field">
                          <span>Or mark it done yourself, with a note on what you did</span>
                          <textarea id={`note-${m.key}`} rows={2} value={note} onChange={(e) => setNote(e.target.value)} minLength={3} required />
                        </label>
                        <button type="submit" className="ap-btn ap-btn--small" aria-label={`Mark ${m.label} done`}>
                          Mark done
                        </button>
                      </form>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ol>
      </div>
      {celebrating !== null && <Celebration index={celebrating} done={done} onClose={() => setCelebrating(null)} />}
    </AppShell>
  );
}
