import { useState } from "react";
import { api } from "../api/client";
import type { Project } from "../api/types";
import { CATEGORIES, categoryLabel } from "./categories";
import { Callout, Card } from "./ui";

/**
 * Title, research question, grade and category, editable by the students who
 * own the project. A new question is saved as the next version, so every
 * earlier one stays in the question's history.
 */
export default function ProjectDetailsCard({
  project,
  canEdit,
  onSaved,
}: {
  project: Project;
  canEdit: boolean;
  onSaved: () => void;
}) {
  const initial = {
    title: project.title,
    question: project.current_question,
    grade_level: project.grade_level,
    category: project.category,
  };
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function start() {
    setForm(initial);
    setError(null);
    setEditing(true);
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const details: Record<string, unknown> = {};
      if (form.title.trim() !== project.title) details.title = form.title.trim();
      if (form.grade_level !== project.grade_level) details.grade_level = form.grade_level;
      if (form.category !== project.category) details.category = form.category;
      if (Object.keys(details).length > 0) await api.updateProject(project.id, details);
      if (form.question.trim() !== project.current_question) {
        await api.selectQuestion(project.id, { question: form.question.trim() });
      }
      setEditing(false);
      onSaved();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const invalid =
    form.title.trim().length < 3 || form.question.trim().length < 5 || form.grade_level < 5 || form.grade_level > 12;

  if (!editing) {
    return (
      <Card
        title="Project details"
        aside={
          canEdit && (
            <button className="btn btn--quiet btn--small" onClick={start}>
              Edit details
            </button>
          )
        }
      >
        <dl className="details-list">
          <div>
            <dt>Title</dt>
            <dd>{project.title}</dd>
          </div>
          <div>
            <dt>Research question</dt>
            <dd>{project.current_question}</dd>
          </div>
          <div>
            <dt>Grade</dt>
            <dd>{project.grade_level}</dd>
          </div>
          <div>
            <dt>Category</dt>
            <dd>{categoryLabel(project.category)}</dd>
          </div>
        </dl>
      </Card>
    );
  }

  return (
    <Card title="Edit project details">
      <label className="field">
        <span className="field__label">Title</span>
        <input type="text" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
      </label>
      <label className="field">
        <span className="field__label">Research question</span>
        <span className="field__hint">Saved as a new version. Your earlier questions stay in its history.</span>
        <textarea value={form.question} onChange={(e) => setForm({ ...form, question: e.target.value })} />
      </label>
      <div className="grid-2">
        <label className="field">
          <span className="field__label">Grade</span>
          <input
            type="number"
            min={5}
            max={12}
            value={form.grade_level}
            onChange={(e) => setForm({ ...form, grade_level: Number(e.target.value) })}
          />
        </label>
        <label className="field">
          <span className="field__label">Category</span>
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
            {CATEGORIES.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error && <Callout tone="flag">{error}</Callout>}
      <div className="row">
        <button className="btn" onClick={save} disabled={busy || invalid}>
          {busy ? "Saving…" : "Save details"}
        </button>
        <button className="btn btn--quiet" onClick={() => setEditing(false)} disabled={busy}>
          Cancel
        </button>
      </div>
    </Card>
  );
}
