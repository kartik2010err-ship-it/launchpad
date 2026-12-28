// Notebook mockup (Phase 3 isn't built yet): entries with bookmarks, a
// session timer, the entry itself, and its edit history.

import { useEffect, useState } from "react";
import AppShell from "./AppShell";
import { HISTORY, NOTEBOOK, READINGS } from "./sample";
import "./screens.css";

function clock(seconds: number) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  return [h, m, s].map((n) => String(n).padStart(2, "0")).join(":");
}

export default function Notebook() {
  const [entries, setEntries] = useState(NOTEBOOK);
  const [filter, setFilter] = useState<"all" | "bookmarked">("all");
  const [running, setRunning] = useState(false);
  const [elapsed, setElapsed] = useState(52 * 60 + 14);
  const current = entries[0];

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(id);
  }, [running]);

  const toggleBookmark = (id: string) => setEntries((list) => list.map((e) => (e.id === id ? { ...e, bookmarked: !e.bookmarked } : e)));
  const shown = entries.filter((e) => filter === "all" || e.bookmarked);

  return (
    <AppShell screen="notebook">
      <p className="ap-mock">Mockup: the notebook arrives in Phase 3. Sample entries.</p>
      <div className="ap-nb">
        <aside className="ap-nb__list" aria-label="Notebook entries">
          <div className="ap-nb__list-head">
            <h1>Notebook</h1>
            <button type="button" className="ap-btn ap-btn--primary ap-btn--small">
              New entry
            </button>
          </div>
          <div className="ap-seg" role="group" aria-label="Show">
            <button type="button" aria-pressed={filter === "all"} onClick={() => setFilter("all")}>
              All
            </button>
            <button type="button" aria-pressed={filter === "bookmarked"} onClick={() => setFilter("bookmarked")}>
              Bookmarked
            </button>
          </div>
          <ul>
            {shown.map((entry) => (
              <li key={entry.id} className={entry.id === current.id ? "is-current" : undefined}>
                <a aria-current={entry.id === current.id ? "page" : undefined} href="#notebook">
                  <span className="ap-nb__date num">{entry.date}</span>
                  <span className="ap-nb__title">{entry.title}</span>
                  <span className="muted num">
                    {entry.kind} · {entry.minutes} min
                  </span>
                </a>
                <button
                  type="button"
                  className={`ap-star${entry.bookmarked ? " is-on" : ""}`}
                  aria-pressed={entry.bookmarked}
                  aria-label={`Bookmark ${entry.title}`}
                  onClick={() => toggleBookmark(entry.id)}
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M6 3h12v18l-6-4.5L6 21z" />
                  </svg>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <article className="ap-nb__entry" aria-labelledby="entry-title">
          <div className="ap-timer">
            <div>
              <p className="muted">{running ? "Session running" : "Session paused"} · this entry</p>
              <p className="ap-timer__time num" aria-live="off">
                {clock(elapsed)}
              </p>
            </div>
            <button type="button" className={`ap-btn ${running ? "" : "ap-btn--primary"}`} onClick={() => setRunning((r) => !r)}>
              {running ? "Pause" : "Start session"}
            </button>
          </div>

          <header className="ap-nb__head">
            <span className="ap-pill ap-pill--yellow">{current.kind}</span>
            <h2 id="entry-title">{current.title}</h2>
            <p className="muted">{current.date}, 2026 · saved · version 3</p>
          </header>

          <div className="ap-nb__body">
            <h3>Setup</h3>
            <p>
              Three basil plants from the same tray, potted the same day in the same soil. A1 has every leaf trimmed to half its area, A2 is untrimmed, and A3 is the control. Same window, same 50 ml of water at 7:30 the night before.
            </p>
            <h3>Readings (grams)</h3>
            <div className="ap-table-wrap" tabIndex={0} role="region" aria-label="Readings table, scrolls sideways">
              <table className="ap-table">
                <thead>
                  <tr>
                    <th scope="col">Time</th>
                    <th scope="col">Pot</th>
                    <th scope="col">Before</th>
                    <th scope="col">After 24 h</th>
                  </tr>
                </thead>
                <tbody>
                  {READINGS.map((r) => (
                    <tr key={r.pot}>
                      <td className="num">{r.time}</td>
                      <td>{r.pot}</td>
                      <td className="num">{r.before}</td>
                      <td className="num">{r.after}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <h3>What went wrong</h3>
            <p>The scale drifted by 0.04 g when I weighed A2 twice. Next time, let it warm up for five minutes and weigh each pot twice.</p>
          </div>
        </article>

        <aside className="ap-nb__history" aria-labelledby="history-title">
          <h2 id="history-title">Edit history</h2>
          <ol>
            {HISTORY.map((h) => (
              <li key={h.when}>
                <p className="num">
                  <strong>{h.when}</strong>
                </p>
                <p className="muted">
                  {h.what} · {h.by}
                </p>
                {h.current ? <span className="ap-pill ap-pill--ok">Current</span> : <button type="button" className="ap-btn ap-btn--quiet ap-btn--small">Restore</button>}
              </li>
            ))}
          </ol>
          <p className="muted ap-nb__note">Every save keeps a version. Restoring one never deletes the newer ones.</p>
        </aside>
      </div>
    </AppShell>
  );
}
