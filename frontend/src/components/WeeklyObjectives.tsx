import { FormEvent, useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { WeeklyObjective } from "../api/types";
import { Card, ErrorNote } from "./ui";
import { addDays, isoDay, mondayOf, weekLabel } from "../lib/dates";

/**
 * The student's own goals for one week, on This Week. They are written by the
 * student, ticked off by the student, and kept week by week so the calendar
 * can show them later.
 */
export default function WeeklyObjectives({ projectId }: { projectId: number }) {
  const thisMonday = mondayOf(new Date());
  const [week, setWeek] = useState<Date>(thisMonday);
  const [items, setItems] = useState<WeeklyObjective[] | null>(null);
  const [canEdit, setCanEdit] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      setItems(await api.objectives(projectId, isoDay(week)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load this week's objectives.");
    }
  }, [projectId, week]);

  useEffect(() => {
    setItems(null);
    void load();
  }, [load]);

  useEffect(() => {
    api
      .progress(projectId)
      .then((p) => setCanEdit(p.can_edit))
      .catch(() => setCanEdit(false));
  }, [projectId]);

  async function add(e: FormEvent) {
    e.preventDefault();
    const text = draft.trim();
    if (!text || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.addObjective(projectId, isoDay(week), text);
      setDraft("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add that objective.");
    } finally {
      setBusy(false);
    }
  }

  async function toggle(item: WeeklyObjective) {
    setError(null);
    const replace = (next: WeeklyObjective) =>
      setItems((rows) => (rows ?? []).map((row) => (row.id === item.id ? next : row)));
    // Tick at once; put it back if the save fails.
    replace({ ...item, done_at: item.done_at ? null : new Date().toISOString() });
    try {
      replace(await api.updateObjective(projectId, item.id, { done: !item.done_at }));
    } catch (err) {
      replace(item);
      setError(err instanceof Error ? err.message : "Could not update that objective.");
    }
  }

  async function remove(item: WeeklyObjective) {
    setError(null);
    try {
      await api.deleteObjective(projectId, item.id);
      setItems((rows) => (rows ?? []).filter((row) => row.id !== item.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove that objective.");
    }
  }

  const done = (items ?? []).filter((row) => row.done_at).length;
  const isThisWeek = isoDay(week) === isoDay(thisMonday);

  return (
    <Card
      title="Objectives for the week"
      aside={
        <div className="objectives__nav" role="group" aria-label="Choose week">
          <button
            type="button"
            className="btn btn--quiet btn--small"
            onClick={() => setWeek((w) => addDays(w, -7))}
            aria-label="Previous week"
          >
            ‹
          </button>
          {!isThisWeek && (
            <button type="button" className="btn btn--quiet btn--small" onClick={() => setWeek(thisMonday)}>
              This week
            </button>
          )}
          <button
            type="button"
            className="btn btn--quiet btn--small"
            onClick={() => setWeek((w) => addDays(w, 7))}
            aria-label="Next week"
          >
            ›
          </button>
        </div>
      }
    >
      <p className="objectives__week">
        <strong>{weekLabel(week)}</strong>
        {items && items.length > 0 && (
          <span className="faint num">
            {" "}
            · {done} of {items.length} done
          </span>
        )}
      </p>

      {error && <ErrorNote message={error} />}
      {items === null && !error && <p className="faint">Loading…</p>}

      {items && items.length === 0 && (
        <p className="muted">
          No objectives for this week yet.
          {canEdit ? " Add the few things you want finished by Sunday." : ""}
        </p>
      )}

      {items && items.length > 0 && (
        <ul className="objectives__list">
          {items.map((item) => (
            <li key={item.id} className={item.done_at ? "is-done" : undefined}>
              <label>
                <input
                  type="checkbox"
                  checked={Boolean(item.done_at)}
                  disabled={!canEdit}
                  onChange={() => toggle(item)}
                />
                <span>{item.text}</span>
              </label>
              {canEdit && (
                <button
                  type="button"
                  className="objectives__remove"
                  aria-label={`Remove “${item.text}”`}
                  onClick={() => remove(item)}
                >
                  ×
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {canEdit && (
        <form className="objectives__add" onSubmit={add}>
          <label className="sr-only" htmlFor={`objective-${projectId}`}>
            New objective for {weekLabel(week)}
          </label>
          <input
            id={`objective-${projectId}`}
            value={draft}
            maxLength={300}
            placeholder="e.g. Set up 10 pots and label them"
            onChange={(e) => setDraft(e.target.value)}
          />
          <button className="btn btn--small" type="submit" disabled={busy || !draft.trim()}>
            Add
          </button>
        </form>
      )}
    </Card>
  );
}

