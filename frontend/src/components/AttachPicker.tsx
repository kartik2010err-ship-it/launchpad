import { useEffect, useId, useState } from "react";
import { api } from "../api/client";
import type { AttachmentIn, Bookmark, Graph } from "../api/types";

/** What the composer shows while something is attached. */
export interface PinnedAttachment extends AttachmentIn {
  title: string;
}

type Kind = AttachmentIn["kind"];

const KIND_LABEL: Record<Kind, string> = {
  graph: "Graph",
  bookmark: "Bookmark",
  passage: "Passage",
};
const PASSAGE_MAX = 8000;

export function describeAttachment(kind: string, title: string): string {
  return `${KIND_LABEL[kind as Kind] ?? "Attachment"}: ${title}`;
}

/**
 * Pick a graph or bookmark from the project, or paste a passage from a paper,
 * to ask the assistant about. Graphs and bookmarks need a project.
 */
export default function AttachPicker({
  projectId,
  onAttach,
  onClose,
}: {
  projectId: number | null;
  onAttach: (attachment: PinnedAttachment) => void;
  onClose: () => void;
}) {
  const [kind, setKind] = useState<Kind>(projectId ? "graph" : "passage");
  const [graphs, setGraphs] = useState<Graph[] | null>(null);
  const [bookmarks, setBookmarks] = useState<Bookmark[] | null>(null);
  const [chosen, setChosen] = useState<string>("");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const ids = useId();

  useEffect(() => {
    if (!projectId) return;
    api
      .graphs(projectId)
      .then(setGraphs)
      .catch(() => setGraphs([]));
    api
      .bookmarks(projectId)
      .then(setBookmarks)
      .catch(() => setBookmarks([]));
  }, [projectId]);

  useEffect(() => {
    setChosen("");
    setError(null);
  }, [kind]);

  const items =
    kind === "graph" ? graphs : kind === "bookmark" ? bookmarks : null;

  function attach() {
    setError(null);
    if (kind === "passage") {
      if (text.replace(/\s/g, "").length < 40) {
        setError("Paste at least a sentence or two of the paper.");
        return;
      }
      onAttach({
        kind,
        title: title.trim() || "Pasted passage",
        text: text.trim(),
      });
      return;
    }
    const item = (items ?? []).find((row) => String(row.id) === chosen);
    if (!item) {
      setError(`Choose a ${kind} first.`);
      return;
    }
    onAttach({ kind, id: item.id, title: item.title });
  }

  return (
    <div className="attach" role="group" aria-labelledby={`${ids}-h`}>
      <div className="attach__head">
        <h2 className="attach__title" id={`${ids}-h`}>
          Ask about…
        </h2>
        <button
          className="btn btn--ghost btn--small"
          type="button"
          onClick={onClose}
        >
          Cancel
        </button>
      </div>

      <div className="view-switch" role="group" aria-label="What to attach">
        {(["graph", "bookmark", "passage"] as Kind[]).map((k) => (
          <button
            key={k}
            type="button"
            aria-pressed={kind === k}
            className={`btn btn--small ${kind === k ? "" : "btn--quiet"}`}
            disabled={k !== "passage" && !projectId}
            onClick={() => setKind(k)}
          >
            {k === "graph"
              ? "A graph"
              : k === "bookmark"
                ? "A bookmark"
                : "A passage"}
          </button>
        ))}
      </div>
      {!projectId ? (
        <p className="faint attach__note">
          Open the assistant from a project to ask about its graphs and
          bookmarks.
        </p>
      ) : null}

      {kind !== "passage" ? (
        items === null ? (
          <p className="faint">Loading…</p>
        ) : items.length === 0 ? (
          <p className="faint">
            {kind === "graph"
              ? "This project has no graphs yet. Make one on the Graphs page."
              : "This project has no bookmarks yet. Add one in the Notebook."}
          </p>
        ) : (
          <label className="field">
            <span className="field__label">
              {kind === "graph" ? "Graph" : "Bookmark"}
            </span>
            <select
              className="input"
              value={chosen}
              onChange={(event) => setChosen(event.target.value)}
            >
              <option value="">Choose…</option>
              {items.map((row) => (
                <option key={row.id} value={row.id}>
                  {row.title}
                </option>
              ))}
            </select>
          </label>
        )
      ) : (
        <>
          <label className="field">
            <span className="field__label">Paper or source (optional)</span>
            <input
              className="input"
              value={title}
              maxLength={200}
              placeholder="e.g. Smith 2024, Microfibre filters"
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
          <label className="field">
            <span className="field__label">
              Paste the abstract or a passage
            </span>
            <textarea
              className="input"
              rows={6}
              value={text}
              maxLength={PASSAGE_MAX}
              onChange={(event) => setText(event.target.value)}
            />
            <span className="faint attach__count">
              {text.length.toLocaleString()} / {PASSAGE_MAX.toLocaleString()}{" "}
              characters
            </span>
          </label>
        </>
      )}

      {error ? (
        <p className="callout callout--flag" role="alert">
          {error}
        </p>
      ) : null}
      <div>
        <button className="btn btn--small" type="button" onClick={attach}>
          Attach
        </button>
      </div>
    </div>
  );
}
