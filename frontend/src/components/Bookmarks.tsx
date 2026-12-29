import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Bookmark } from "../api/types";
import { Card, ErrorNote } from "./ui";

type Draft = { url: string; title: string; note: string; tags: string };
const EMPTY: Draft = { url: "", title: "", note: "", tags: "" };

function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

function splitTags(value: string): string[] {
  return value
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
}

/** Saved sources for the project: a link, why it matters, and tags to find it again. */
export default function Bookmarks({ projectId, canEdit }: { projectId: number; canEdit: boolean }) {
  const [rows, setRows] = useState<Bookmark[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState<string | null>(null);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setRows(await api.bookmarks(projectId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load bookmarks.");
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const tags = useMemo(() => {
    const counts = new Map<string, number>();
    for (const row of rows ?? []) for (const t of row.tags) counts.set(t, (counts.get(t) ?? 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  }, [rows]);

  const shown = useMemo(() => {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    return (rows ?? []).filter((row) => {
      if (tag && !row.tags.includes(tag)) return false;
      const hay = [row.title, row.url, row.note ?? "", row.tags.join(" ")].join(" ").toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  }, [rows, query, tag]);

  function open(row?: Bookmark) {
    setError(null);
    setEditing(row ? row.id : "new");
    setDraft(row ? { url: row.url, title: row.title, note: row.note ?? "", tags: row.tags.join(", ") } : EMPTY);
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const payload = { url: draft.url.trim(), title: draft.title.trim(), note: draft.note.trim(), tags: splitTags(draft.tags) };
    try {
      if (editing === "new") await api.addBookmark(projectId, payload);
      else if (typeof editing === "number") await api.updateBookmark(projectId, editing, payload);
      setEditing(null);
      setDraft(EMPTY);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the bookmark.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(row: Bookmark) {
    setError(null);
    try {
      await api.deleteBookmark(projectId, row.id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove the bookmark.");
    }
  }

  const form = (
    <form className="bookmark__form" onSubmit={save}>
      <label className="field">
        <span className="field__label">Link</span>
        <input required value={draft.url} maxLength={2000} placeholder="https://…" onChange={(e) => setDraft({ ...draft, url: e.target.value })} />
      </label>
      <label className="field">
        <span className="field__label">Title</span>
        <input required value={draft.title} maxLength={300} onChange={(e) => setDraft({ ...draft, title: e.target.value })} />
      </label>
      <label className="field">
        <span className="field__label">Note</span>
        <span className="field__hint">Why it matters, or which part you'll use.</span>
        <textarea value={draft.note} maxLength={5000} onChange={(e) => setDraft({ ...draft, note: e.target.value })} />
      </label>
      <label className="field">
        <span className="field__label">Tags</span>
        <span className="field__hint">Separate with commas, e.g. methods, background</span>
        <input value={draft.tags} onChange={(e) => setDraft({ ...draft, tags: e.target.value })} />
      </label>
      <div className="row">
        <button className="btn" type="submit" disabled={busy || !draft.url.trim() || !draft.title.trim()}>
          {editing === "new" ? "Save bookmark" : "Save changes"}
        </button>
        <button className="btn btn--quiet" type="button" onClick={() => setEditing(null)}>
          Cancel
        </button>
      </div>
    </form>
  );

  return (
    <Card
      title="Bookmarks"
      aside={
        canEdit && editing === null ? (
          <button type="button" className="btn btn--small" onClick={() => open()}>
            Add bookmark
          </button>
        ) : undefined
      }
    >
      {error && <ErrorNote message={error} />}
      {editing === "new" && form}

      {rows && rows.length > 0 && (
        <div className="bookmark__filters">
          <label className="field m-0">
            <span className="sr-only">Search bookmarks</span>
            <input type="search" placeholder="Search titles, notes, links and tags" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          {tags.length > 0 && (
            <div className="bookmark__tags" role="group" aria-label="Filter by tag">
              {tags.map(([name, count]) => (
                <button
                  key={name}
                  type="button"
                  className={`bookmark__tag${tag === name ? " is-on" : ""}`}
                  aria-pressed={tag === name}
                  onClick={() => setTag(tag === name ? null : name)}
                >
                  {name} <span className="num">{count}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {rows === null && !error && <p className="faint">Loading…</p>}
      {rows && rows.length === 0 && editing !== "new" && (
        <p className="muted m-0">
          No bookmarks yet.{canEdit ? " Save the papers and pages you'll want to cite or come back to." : ""}
        </p>
      )}
      {rows && rows.length > 0 && shown.length === 0 && <p className="muted">No bookmarks match.</p>}

      <ul className="bookmark__list">
        {shown.map((row) =>
          editing === row.id ? (
            <li key={row.id}>{form}</li>
          ) : (
            <li key={row.id}>
              <a href={row.url} target="_blank" rel="noopener noreferrer" className="bookmark__title">
                {row.title}
              </a>
              <span className="faint bookmark__host">{host(row.url)}</span>
              {row.note && <p className="bookmark__note">{row.note}</p>}
              <div className="bookmark__meta">
                {row.tags.map((t) => (
                  <button key={t} type="button" className="bookmark__tag" onClick={() => setTag(t)}>
                    {t}
                  </button>
                ))}
                <span className="bookmark__actions">
                  <Link
                    className="btn btn--quiet btn--small"
                    to={`../assistant?bookmark=${row.id}`}
                    aria-label={`Ask the assistant about “${row.title}”`}
                  >
                    Ask about this
                  </Link>
                  {canEdit && (
                    <>
                      <button type="button" className="btn btn--quiet btn--small" onClick={() => open(row)}>
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn--quiet btn--small"
                        aria-label={`Remove bookmark “${row.title}”`}
                        onClick={() => remove(row)}
                      >
                        Remove
                      </button>
                    </>
                  )}
                </span>
              </div>
            </li>
          ),
        )}
      </ul>
    </Card>
  );
}
