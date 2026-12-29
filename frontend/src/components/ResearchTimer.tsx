import { FormEvent, useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { ResearchSessions } from "../api/types";
import { Card, ErrorNote } from "./ui";

const MAX_MINUTES = 12 * 60;

function storageKey(projectId: number) {
  return `research-coach-timer-${projectId}`;
}

export function formatMinutes(total: number): string {
  if (total < 60) return `${total} min`;
  const h = Math.floor(total / 60);
  const m = total % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

function clock(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000));
  const hh = String(Math.floor(s / 3600)).padStart(2, "0");
  const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${hh}:${mm}:${ss}`;
}

/**
 * Start it when you sit down to work, stop it when you finish. A running timer
 * survives a reload (its start time is kept in this browser). Stopping asks
 * what you worked on, then saves a timed session to the project.
 */
export default function ResearchTimer({ projectId, canEdit }: { projectId: number; canEdit: boolean }) {
  const [data, setData] = useState<ResearchSessions | null>(null);
  const [startedAt, setStartedAt] = useState<string | null>(() => localStorage.getItem(storageKey(projectId)));
  const [stoppedAt, setStoppedAt] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.researchSessions(projectId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load your sessions.");
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!startedAt || stoppedAt) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [startedAt, stoppedAt]);

  function start() {
    const iso = new Date().toISOString();
    localStorage.setItem(storageKey(projectId), iso);
    setStartedAt(iso);
    setStoppedAt(null);
    setNow(Date.now());
    setError(null);
  }

  function stop() {
    setStoppedAt(new Date().toISOString());
  }

  function discard() {
    localStorage.removeItem(storageKey(projectId));
    setStartedAt(null);
    setStoppedAt(null);
    setNote("");
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!startedAt || !stoppedAt) return;
    setBusy(true);
    setError(null);
    try {
      await api.addResearchSession(projectId, { started_at: startedAt, ended_at: stoppedAt, note: note.trim() || undefined });
      discard();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the session.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(sessionId: number) {
    setError(null);
    try {
      await api.deleteResearchSession(projectId, sessionId);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove that session.");
    }
  }

  const elapsedMs = startedAt ? (stoppedAt ? Date.parse(stoppedAt) : now) - Date.parse(startedAt) : 0;
  const elapsedMinutes = Math.round(elapsedMs / 60000);

  return (
    <Card title="Research timer">
      <p className="timer__totals">
        <span>
          This week <strong className="num">{formatMinutes(data?.minutes_this_week ?? 0)}</strong>
        </span>
        <span>
          All time <strong className="num">{formatMinutes(data?.minutes_total ?? 0)}</strong>
        </span>
      </p>

      {error && <ErrorNote message={error} />}

      {canEdit && !startedAt && (
        <button type="button" className="btn" onClick={start}>
          Start timer
        </button>
      )}

      {startedAt && !stoppedAt && (
        <div className="timer__running">
          <span className="timer__clock num" role="timer" aria-label="Time spent this session">
            {clock(elapsedMs)}
          </span>
          <button type="button" className="btn" onClick={stop}>
            Stop
          </button>
        </div>
      )}

      {startedAt && stoppedAt && (
        <form className="timer__save" onSubmit={save}>
          <p className="m-0">
            You worked for <strong>{formatMinutes(Math.max(elapsedMinutes, 0))}</strong>.
            {elapsedMinutes < 1 && " Sessions shorter than a minute aren't saved."}
            {elapsedMinutes > MAX_MINUTES && " That's over 12 hours, so the timer was probably left running and can't be saved."}
          </p>
          <label className="field">
            <span className="field__label">What did you work on?</span>
            <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Ran trials 4–6" />
          </label>
          <div className="row">
            <button className="btn" type="submit" disabled={busy || elapsedMinutes < 1 || elapsedMinutes > MAX_MINUTES}>
              Save session
            </button>
            <button className="btn btn--quiet" type="button" onClick={discard}>
              Discard
            </button>
          </div>
        </form>
      )}

      {data && data.sessions.length > 0 && (
        <ul className="timer__list">
          {data.sessions.slice(0, 5).map((s) => (
            <li key={s.id}>
              <span className="num">
                {new Date(s.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })} ·{" "}
                {formatMinutes(s.minutes)}
              </span>
              <span className="timer__note">{s.note ?? ""}</span>
              {canEdit && (
                <button
                  type="button"
                  className="objectives__remove"
                  aria-label={`Remove the ${formatMinutes(s.minutes)} session`}
                  onClick={() => remove(s.id)}
                >
                  ×
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {data && data.sessions.length === 0 && !startedAt && (
        <p className="muted m-0">No timed sessions yet.</p>
      )}
    </Card>
  );
}
