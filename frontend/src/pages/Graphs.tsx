import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import type { Graph, GraphSettings } from "../api/types";
import Chart from "../components/Chart";
import { Callout, Card, ErrorNote, Pill } from "../components/ui";
import { MAX_FILE_BYTES, numericShare, parseCsv } from "../lib/csv";
import { useProject } from "./ProjectLayout";

const MAX_SERIES = { bar: 4, line: 4, scatter: 3 } as const;
const KINDS: { key: GraphSettings["kind"]; label: string; hint: string }[] = [
  { key: "bar", label: "Bar", hint: "Compare groups, like each mesh size or each brand." },
  { key: "line", label: "Line", hint: "Show change over time or as something increases." },
  { key: "scatter", label: "Scatter", hint: "Two measurements of each item, to look for a relationship." },
];
// Columns that count trials rather than measure anything.
const COUNTER = /^(trial|run|rep|replicate|sample|test|#|no\.?|id|n)\b/i;

interface Table {
  columns: string[];
  rows: string[][];
  source_name: string | null;
}

function guessSettings(table: Table, title: string): GraphSettings {
  const numeric = table.columns.map((_, i) => numericShare(table.rows, i) >= 0.8);
  const x = 0;
  const candidates = table.columns.map((_, i) => i).filter((i) => i !== x && numeric[i]);
  const y = candidates.find((i) => !COUNTER.test(table.columns[i])) ?? candidates[0];
  const xValues = table.rows.map((r) => r[x]).filter(Boolean);
  const repeated = new Set(xValues).size < xValues.length;
  const kind: GraphSettings["kind"] = numeric[x] && !repeated ? "line" : "bar";
  return { title, kind, x_column: x, y_columns: y === undefined ? [] : [y], x_label: null, y_label: null, caption: null };
}

function SettingsForm({
  table,
  value,
  onChange,
}: {
  table: Table;
  value: GraphSettings;
  onChange: (next: GraphSettings) => void;
}) {
  const numeric = useMemo(() => table.columns.map((_, i) => numericShare(table.rows, i) > 0), [table]);
  const limit = MAX_SERIES[value.kind];
  const set = (patch: Partial<GraphSettings>) => onChange({ ...value, ...patch });

  return (
    <div className="graph-form">
      <label className="field">
        <span className="field__label">Title</span>
        <input required maxLength={200} value={value.title} onChange={(e) => set({ title: e.target.value })} />
      </label>

      <fieldset className="field graph-form__kinds">
        <legend className="field__label">Kind of graph</legend>
        {KINDS.map((k) => (
          <label key={k.key} className="graph-form__kind">
            <input
              type="radio"
              name="kind"
              checked={value.kind === k.key}
              onChange={() => set({ kind: k.key, y_columns: value.y_columns.slice(0, MAX_SERIES[k.key]) })}
            />
            <span>
              <strong>{k.label}</strong> <span className="faint">{k.hint}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <label className="field">
        <span className="field__label">Across the bottom (x-axis)</span>
        <select
          value={value.x_column}
          onChange={(e) => {
            const x = Number(e.target.value);
            set({ x_column: x, y_columns: value.y_columns.filter((y) => y !== x) });
          }}
        >
          {table.columns.map((c, i) => (
            <option key={i} value={i}>
              {c}
            </option>
          ))}
        </select>
      </label>

      <fieldset className="field">
        <legend className="field__label">Plot these columns</legend>
        <span className="field__hint">
          Only columns with numbers can be plotted. Up to {limit} on a {value.kind} graph.
        </span>
        <div className="graph-form__columns">
          {table.columns.map((c, i) => {
            if (i === value.x_column) return null;
            const checked = value.y_columns.includes(i);
            const disabled = !numeric[i] || (!checked && value.y_columns.length >= limit);
            return (
              <label key={i} className={disabled && !checked ? "faint" : undefined}>
                <input
                  type="checkbox"
                  checked={checked}
                  disabled={disabled}
                  onChange={() =>
                    set({
                      y_columns: checked
                        ? value.y_columns.filter((y) => y !== i)
                        : [...value.y_columns, i].sort((a, b) => a - b),
                    })
                  }
                />{" "}
                {c}
                {!numeric[i] && " (no numbers)"}
              </label>
            );
          })}
        </div>
      </fieldset>

      <div className="grid-2">
        <label className="field">
          <span className="field__label">X-axis label</span>
          <span className="field__hint">Include units, e.g. Mesh size (µm)</span>
          <input
            maxLength={100}
            value={value.x_label ?? ""}
            placeholder={table.columns[value.x_column]}
            onChange={(e) => set({ x_label: e.target.value })}
          />
        </label>
        <label className="field">
          <span className="field__label">Y-axis label</span>
          <span className="field__hint">Include units, e.g. Fibres caught (count)</span>
          <input
            maxLength={100}
            value={value.y_label ?? ""}
            placeholder={value.y_columns.length === 1 ? table.columns[value.y_columns[0]] : "Value"}
            onChange={(e) => set({ y_label: e.target.value })}
          />
        </label>
      </div>

      <label className="field">
        <span className="field__label">Caption</span>
        <span className="field__hint">One or two sentences on what the graph shows. Judges read captions.</span>
        <textarea maxLength={2000} value={value.caption ?? ""} onChange={(e) => set({ caption: e.target.value })} />
      </label>
    </div>
  );
}

function NewGraph({ projectId, onSaved }: { projectId: number; onSaved: () => void }) {
  const [table, setTable] = useState<Table | null>(null);
  const [notes, setNotes] = useState<string[]>([]);
  const [settings, setSettings] = useState<GraphSettings | null>(null);
  const [paste, setPaste] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function load(text: string, source: string | null) {
    setError(null);
    try {
      const parsed = parseCsv(text);
      const t = { columns: parsed.columns, rows: parsed.rows, source_name: source };
      setTable(t);
      setNotes(parsed.notes);
      setSettings(guessSettings(t, source ? source.replace(/\.(csv|tsv|txt)$/i, "") : "My graph"));
    } catch (e) {
      setError(e instanceof Error ? e.message : "That file couldn't be read.");
    }
  }

  async function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (/\.(xlsx|xls|numbers|ods)$/i.test(file.name)) {
      setError("That's a spreadsheet file, not a CSV. In your spreadsheet app choose File → Download (or Export) → CSV, then upload that.");
      return;
    }
    if (file.size > MAX_FILE_BYTES) {
      setError("That file is over 1 MB. Graph a smaller part of your data, or remove columns you don't need.");
      return;
    }
    load(await file.text(), file.name);
  }

  function reset() {
    setTable(null);
    setSettings(null);
    setNotes([]);
    setPaste("");
    setError(null);
  }

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!table || !settings) return;
    setBusy(true);
    setError(null);
    try {
      await api.addGraph(projectId, { ...table, ...settings, title: settings.title.trim() });
      reset();
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the graph.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title={<h2 className="card__h">New graph</h2>}>
      {error && <ErrorNote message={error} />}
      {!table && (
        <div className="graph-new">
          <label className="field">
            <span className="field__label">Upload a CSV file</span>
            <span className="field__hint">
              From Excel, Google Sheets or Numbers: File → Download (or Export) → CSV. The first row should be the
              column names.
            </span>
            <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={onFile} />
          </label>
          <label className="field">
            <span className="field__label">Or paste your data</span>
            <span className="field__hint">Select the cells in your spreadsheet, including the header row, and paste.</span>
            <textarea value={paste} onChange={(e) => setPaste(e.target.value)} rows={5} className="mono" />
          </label>
          <div>
            <button type="button" className="btn btn--small" disabled={!paste.trim()} onClick={() => load(paste, null)}>
              Use pasted data
            </button>
          </div>
        </div>
      )}

      {table && settings && (
        <form onSubmit={save} className="stack">
          <p className="m-0">
            Read <strong>{table.rows.length}</strong> row{table.rows.length === 1 ? "" : "s"} and{" "}
            <strong>{table.columns.length}</strong> columns{table.source_name ? ` from ${table.source_name}` : ""}.
          </p>
          {notes.length > 0 && (
            <Callout tone="note">
              {notes.map((n) => (
                <p key={n} className="m-0">
                  {n}
                </p>
              ))}
            </Callout>
          )}
          <div className="graph-new__layout">
            <SettingsForm table={table} value={settings} onChange={setSettings} />
            <div className="graph-new__preview">
              <div className="faint">Preview</div>
              {settings.y_columns.length ? (
                <Chart spec={{ ...settings, columns: table.columns, rows: table.rows }} />
              ) : (
                <p className="muted">Choose at least one column with numbers to plot.</p>
              )}
            </div>
          </div>
          <div className="row">
            <button className="btn" type="submit" disabled={busy || !settings.title.trim() || !settings.y_columns.length}>
              Save graph
            </button>
            <button className="btn btn--quiet" type="button" onClick={reset}>
              Start over
            </button>
          </div>
        </form>
      )}
    </Card>
  );
}

function GraphCard({
  graph,
  projectId,
  canEdit,
  onChanged,
}: {
  graph: Graph;
  projectId: number;
  canEdit: boolean;
  onChanged: () => void;
}) {
  const [editing, setEditing] = useState<GraphSettings | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      onChanged();
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "That didn't work. Try again.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  const spec = editing ? { ...graph, ...editing } : graph;

  return (
    <Card
      title={<h2 className="card__h">{graph.title}</h2>}
      aside={graph.on_poster ? <Pill tone="ok">On the poster</Pill> : undefined}
    >
      {error && <ErrorNote message={error} />}
      {editing ? (
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault();
            if (await run(() => api.updateGraph(projectId, graph.id, editing))) setEditing(null);
          }}
        >
          <div className="graph-new__layout">
            <SettingsForm table={graph} value={editing} onChange={setEditing} />
            <div className="graph-new__preview">
              {editing.y_columns.length ? <Chart spec={spec} /> : <p className="muted">Choose a column to plot.</p>}
            </div>
          </div>
          <div className="row">
            <button className="btn btn--small" type="submit" disabled={busy || !editing.y_columns.length || !editing.title.trim()}>
              Save changes
            </button>
            <button className="btn btn--quiet btn--small" type="button" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          <Chart spec={graph} />
          {graph.caption && <p className="graph__caption">{graph.caption}</p>}
          <p className="faint graph__source">
            {graph.source_name ? `From ${graph.source_name} · ` : ""}
            {graph.rows.length} rows
          </p>
          <div className="row graph__actions">
            <Link className="btn btn--ghost btn--small" to={`../assistant?graph=${graph.id}`}>
              Ask about this graph
            </Link>
            {canEdit && (
              <>
                <button
                  type="button"
                  className={`btn btn--small${graph.on_poster ? " btn--quiet" : ""}`}
                  disabled={busy}
                  onClick={() => run(() => api.updateGraph(projectId, graph.id, { on_poster: !graph.on_poster }))}
                >
                  {graph.on_poster ? "Remove from poster" : "Add to poster"}
                </button>
                <button
                  type="button"
                  className="btn btn--quiet btn--small"
                  onClick={() =>
                    setEditing({
                      title: graph.title,
                      kind: graph.kind,
                      x_column: graph.x_column,
                      y_columns: graph.y_columns,
                      x_label: graph.x_label,
                      y_label: graph.y_label,
                      caption: graph.caption,
                    })
                  }
                >
                  Edit
                </button>
                {confirmDelete ? (
                  <>
                    <button
                      type="button"
                      className="btn btn--danger btn--small"
                      disabled={busy}
                      onClick={() => run(() => api.deleteGraph(projectId, graph.id))}
                    >
                      Delete “{graph.title}”
                    </button>
                    <button type="button" className="btn btn--quiet btn--small" onClick={() => setConfirmDelete(false)}>
                      Keep it
                    </button>
                  </>
                ) : (
                  <button type="button" className="btn btn--quiet btn--small" onClick={() => setConfirmDelete(true)}>
                    Delete
                  </button>
                )}
              </>
            )}
          </div>
          {graph.on_poster && (
            <p className="faint m-0">
              Shown in the Figures part of your <Link to="../poster">poster</Link>.
            </p>
          )}
        </>
      )}
    </Card>
  );
}

export default function Graphs() {
  const { project } = useProject();
  const [graphs, setGraphs] = useState<Graph[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [canEdit, setCanEdit] = useState(false);

  const load = useCallback(async () => {
    try {
      setGraphs(await api.graphs(project.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load your graphs.");
    }
  }, [project.id]);

  useEffect(() => {
    void load();
    api
      .progress(project.id)
      .then((p) => setCanEdit(p.can_edit))
      .catch(() => setCanEdit(false));
  }, [load, project.id]);

  return (
    <div className="stack">
      <header className="page-head">
        <h1>Graphs</h1>
        <p>
          Turn your measurements into graphs. Repeated trials are averaged, with error bars, and every graph can show
          the numbers behind it.
        </p>
      </header>

      {error && <ErrorNote message={error} />}
      {canEdit && <NewGraph projectId={project.id} onSaved={load} />}

      {graphs === null && !error && <p className="faint">Loading…</p>}
      {graphs && graphs.length === 0 && (
        <p className="muted">
          No graphs yet.{canEdit ? " Upload a CSV of your data above to make the first one." : ""}
        </p>
      )}
      {graphs?.map((g) => (
        <GraphCard key={g.id} graph={g} projectId={project.id} canEdit={canEdit} onChanged={load} />
      ))}
    </div>
  );
}
