import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { AnswerHistory, OutdatedItem } from "../api/types";
import { Callout, Pill, formatDate } from "./ui";

const UPDATE_LABEL: Record<string, string> = {
  evaluation: "Update evaluation",
  research_plan: "Update plan",
};

/**
 * Results built from the answers that were made before the answers last
 * changed. Nothing is redone automatically: one button re-runs them, and the
 * earlier results are kept (score history still shows them).
 */
export default function OutOfDate({
  projectId,
  items,
  canEdit,
  only,
  linkToPages = false,
  onUpdated,
}: {
  projectId: number;
  items: OutdatedItem[];
  canEdit: boolean;
  only?: OutdatedItem["key"];
  linkToPages?: boolean;
  onUpdated: (history: AnswerHistory) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const stale = items.filter((item) => item.out_of_date && (!only || item.key === only));
  if (stale.length === 0) return null;

  async function update() {
    setBusy(true);
    setError(null);
    try {
      onUpdated(await api.updateOutdated(projectId));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const label =
    stale.length === 1 ? UPDATE_LABEL[stale[0].key] ?? "Update" : "Update evaluation and plan";

  return (
    <Callout tone="warn" title="Out of date">
      <p>Your project changed after {stale.length === 1 ? "this was" : "these were"} made, so {stale.length === 1 ? "it describes" : "they describe"} the project as it was.</p>
      <ul className="outdated-list">
        {stale.map((item) => (
          <li key={item.key}>
            <div>
              <Pill tone="warn">Out of date</Pill>{" "}
              {linkToPages ? <Link to={`/projects/${projectId}/${item.page}`}>{item.label}</Link> : item.label}
              <span className="faint"> · made {formatDate(item.made_at)}</span>
            </div>
            <ul className="tight-list faint">
              {item.changes.slice(0, 4).map((change) => (
                <li key={change}>{change}</li>
              ))}
              {item.changes.length > 4 && <li>and {item.changes.length - 4} more changes</li>}
            </ul>
          </li>
        ))}
      </ul>
      {canEdit ? (
        <>
          <button className="btn" onClick={update} disabled={busy}>
            {busy ? "Updating…" : label}
          </button>
          <p className="faint mt-2 mb-0">
            Your earlier {stale.length === 1 ? "version is" : "versions are"} kept. Nothing else in your project changes.
          </p>
        </>
      ) : (
        <p className="faint mb-0">The student who owns this project can update it.</p>
      )}
      {error && <p className="mb-0">{error}</p>}
    </Callout>
  );
}
