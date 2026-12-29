import { useState } from "react";
import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import type { Project } from "../api/types";
import { useWorkspace } from "../state/workspace";
import { Callout, Card } from "./ui";

/**
 * Move a project from the student's personal workspace into a club they've joined.
 * Shown only to the project's owner, and only when there's a club to move it into.
 * Before anything happens it names everyone in that club who will be able to open it.
 */
export default function MoveToClub({ project, onMoved }: { project: Project; onMoved: () => void }) {
  const options = useAsync(() => api.moveOptions(project.id), [project.id, project.workspace_id]);
  const { reload: reloadWorkspaces, select } = useWorkspace();
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [moved, setMoved] = useState<string | null>(null);

  if (moved) {
    return (
      <Callout tone="note" title={`Moved to ${moved}`}>
        <p>Everything came with it. It's private in the club: only the people you were shown can open it.</p>
      </Callout>
    );
  }
  if (!options.data?.can_move) return null;

  const targets = options.data.targets;
  const target = targets.find((t) => t.workspace_id === (chosen ?? targets[0].workspace_id)) ?? targets[0];

  async function confirm() {
    setBusy(true);
    setProblem(null);
    try {
      await api.moveProject(project.id, target.workspace_id);
      await reloadWorkspaces();
      select(target.workspace_id);
      setMoved(target.name);
      onMoved();
    } catch (err) {
      setProblem(err instanceof Error ? err.message : "The project couldn't be moved.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="Move to a club">
      {!open ? (
        <div className="stack">
          <p className="muted m-0">
            This project is in your personal workspace. You can move it into{" "}
            {targets.length === 1 ? <strong>{targets[0].name}</strong> : "a club you've joined"}, with all of its notebook,
            graphs, poster, milestones and weekly objectives.
          </p>
          <div>
            <button type="button" className="btn btn--quiet btn--small" onClick={() => setOpen(true)}>
              Move to a club…
            </button>
          </div>
        </div>
      ) : (
        <div className="stack">
          {targets.length > 1 && (
            <label className="field">
              <span className="field__label">Club</span>
              <select value={target.workspace_id} onChange={(e) => setChosen(Number(e.target.value))}>
                {targets.map((t) => (
                  <option key={t.workspace_id} value={t.workspace_id}>
                    {t.name}
                    {t.organization_name ? ` (${t.organization_name})` : ""}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Callout tone="warn" title={`Who will be able to see it in ${target.name}`}>
            {target.viewers.length ? (
              <>
                <p>Besides you, these people will be able to open this project and read everything in it:</p>
                <ul className="tight-list" aria-label="People who will be able to see it">
                  {target.viewers.map((v) => (
                    <li key={`${v.name}-${v.role}`}>
                      {v.name} ({v.role.toLowerCase()})
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p>No one else in the club will be able to open it.</p>
            )}
            <p>
              {target.others === 1
                ? "The other member of the club won't, unless you later share it with the whole club. "
                : target.others > 1
                  ? `The other ${target.others} members of the club won't, unless you later share it with the whole club. `
                  : ""}
              A mentor the club assigns to you will also be able to see it. You can't move it back to your personal workspace
              afterwards.
            </p>
          </Callout>
          {problem && <Callout tone="flag">{problem}</Callout>}
          <div className="row gap-2">
            <button type="button" className="btn btn--small" disabled={busy} onClick={confirm}>
              {busy ? "Moving…" : `Move to ${target.name}`}
            </button>
            <button type="button" className="btn btn--quiet btn--small" disabled={busy} onClick={() => setOpen(false)}>
              Cancel
            </button>
          </div>
        </div>
      )}
    </Card>
  );
}
