import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Chart from "../components/Chart";
import { api } from "../api/client";
import { useAsync } from "../api/useAsync";
import { useProject } from "./ProjectLayout";
import type { PosterBoard as Board, PosterCritique, PosterLayout } from "../api/types";
import PosterBoard from "../components/PosterBoard";
import PosterPrint from "../components/PosterPrint";
import { defaultBoard, reconcile, sameBoard } from "../lib/board";
import { BasisChip, Callout, Card, ErrorNote, Gauge, Loading, Pill } from "../components/ui";

function LayoutPreview({ layout, selected, onSelect }: { layout: PosterLayout; selected: boolean; onSelect: () => void }) {
  const columns = Object.entries(layout.columns);
  return (
    <div
      className="card"
      style={{
        borderColor: selected ? "var(--accent)" : undefined,
        boxShadow: selected ? "0 0 0 1px var(--accent)" : undefined,
        cursor: "pointer",
      }}
      onClick={onSelect}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === "Enter" && onSelect()}
    >
      <div className="card__title">
        <h3>{layout.name}</h3>
        <Pill tone={selected ? "ok" : "neutral"}>fit {layout.fit_score}</Pill>
      </div>

      {/* A miniature of the board itself: the fastest way to judge a layout. */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: `repeat(${columns.length}, 1fr)`,
          gap: "4px",
          background: "var(--surface-sunk)",
          padding: "4px",
          borderRadius: "2px",
          marginBottom: "0.7rem",
        }}
      >
        {columns.map(([name, sections]) => (
          <div key={name} style={{ display: "flex", flexDirection: "column", gap: "3px" }}>
            {sections.map((section) => (
              <div
                key={section}
                style={{
                  background: "var(--surface)",
                  border: "1px solid var(--rule)",
                  fontSize: "0.62rem",
                  padding: "3px 4px",
                  color: "var(--ink-soft)",
                  overflow: "hidden",
                  whiteSpace: "nowrap",
                  textOverflow: "ellipsis",
                }}
              >
                {section.replace(/_/g, " ")}
              </div>
            ))}
          </div>
        ))}
      </div>

      <p className="muted mb-0">
        {layout.why_it_fits}
      </p>
    </div>
  );
}

export default function Poster() {
  const { project } = useProject();
  const plan = useAsync(() => api.posterPlan(project.id), [project.id]);
  const saved = useAsync(() => api.getPoster(project.id), [project.id]);
  const graphs = useAsync(() => api.graphs(project.id), [project.id]);
  const posterGraphs = (graphs.data ?? []).filter((g) => g.on_poster);

  const [sections, setSections] = useState<Record<string, string>>({});
  const [layoutKey, setLayoutKey] = useState<string | null>(null);
  const [critique, setCritique] = useState<PosterCritique | null>(null);
  const [busy, setBusy] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [canEdit, setCanEdit] = useState(false);
  // The student's own arrangement; null means "follow the chosen layout".
  const [board, setBoard] = useState<Board | null>(null);
  const [boardStatus, setBoardStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const saveTimer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (saved.data) {
      setSections(saved.data.sections ?? {});
      setLayoutKey(saved.data.layout_key ?? null);
      setBoard(saved.data.board ?? null);
    }
  }, [saved.data]);

  useEffect(() => {
    api
      .progress(project.id)
      .then((p) => setCanEdit(p.can_edit))
      .catch(() => setCanEdit(false));
  }, [project.id]);

  useEffect(() => () => window.clearTimeout(saveTimer.current), []);

  const sectionKeys = useMemo(() => (plan.data?.sections ?? []).map((s) => s.key), [plan.data]);
  const shownBoard = useMemo(() => {
    const all = graphs.data ?? [];
    return board ? reconcile(board, sectionKeys, all) : defaultBoard(sectionKeys, layoutKey, all);
  }, [board, sectionKeys, layoutKey, graphs.data]);
  const layoutDefault = useMemo(
    () => defaultBoard(sectionKeys, layoutKey, graphs.data ?? []),
    [sectionKeys, layoutKey, graphs.data],
  );

  function changeBoard(next: Board) {
    setBoard(next);
    setBoardStatus("saving");
    window.clearTimeout(saveTimer.current);
    saveTimer.current = window.setTimeout(async () => {
      try {
        await api.savePoster(project.id, { board: next });
        setBoardStatus("saved");
      } catch {
        setBoardStatus("error");
      }
    }, 500);
  }

  async function save() {
    setBusy(true);
    setError(null);
    try {
      await api.savePoster(project.id, { layout_key: layoutKey, sections });
      setDirty(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the draft.");
    } finally {
      setBusy(false);
    }
  }

  async function runCritique() {
    setBusy(true);
    setError(null);
    try {
      if (canEdit && dirty) {
        await api.savePoster(project.id, { layout_key: layoutKey, sections });
        setDirty(false);
      }
      setCritique(await api.critiquePoster(project.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not run the critique.");
    } finally {
      setBusy(false);
    }
  }

  function printPoster() {
    document.body.classList.add("print-poster");
    const done = () => {
      document.body.classList.remove("print-poster");
      window.removeEventListener("afterprint", done);
    };
    window.addEventListener("afterprint", done);
    window.print();
  }

  if (plan.loading) return <Loading what="Building the poster plan" />;
  if (plan.error) return <ErrorNote message={plan.error} />;
  if (!plan.data) return null;

  const wordCount = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0);

  return (
    <div className="stack">
      <header className="page-head">
        <div className="row row--between">
          <div>
            <h1>Poster</h1>
            <p>
              Section-by-section coaching against what judges read first. Word counts are guides, and the flags below
              only fire when a section is far off.
            </p>
          </div>
          <div className="row">
            {canEdit && (
              <button className="btn btn--quiet btn--small" onClick={save} disabled={busy || !dirty}>
                {dirty ? "Save draft" : "Saved"}
              </button>
            )}
            <button className="btn btn--quiet btn--small" onClick={printPoster}>
              Save as PDF
            </button>
            <button className="btn btn--small" onClick={runCritique} disabled={busy}>
              {canEdit ? "Critique my draft" : "Critique this draft"}
            </button>
          </div>
        </div>
      </header>
      {error && <ErrorNote message={error} />}

      {critique && (
        <Card
          title={
            <h3>
              Poster quality <BasisChip basis={critique.basis} />
            </h3>
          }
        >
          <Gauge label="Draft quality" value={critique.score} basis={critique.basis} />
          <div className="grid-2 mt-4">
            {critique.main_problems.length > 0 && (
              <div>
                <div className="faint">Main problems</div>
                <ul className="tick-list tick-list--minus">
                  {critique.main_problems.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {critique.text_length_flags.length > 0 && (
              <div>
                <div className="faint">Length flags</div>
                <ul className="tick-list tick-list--arrow">
                  {critique.text_length_flags.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {critique.strengths.length > 0 && (
              <div>
                <div className="faint">Working well</div>
                <ul className="tick-list tick-list--plus">
                  {critique.strengths.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          <p className="faint mt-4 mb-0">
            {critique.disclaimer}
          </p>
        </Card>
      )}

      <h2>Layout</h2>
      <div className="grid-2">
        {plan.data.layouts.map((layout) => (
          <LayoutPreview
            key={layout.key}
            layout={layout}
            selected={layoutKey === layout.key}
            onSelect={() => {
              if (!canEdit) return;
              setLayoutKey(layout.key);
              setDirty(true);
            }}
          />
        ))}
      </div>

      <div className="row row--between board-head">
        <h2>Board</h2>
        <span className="faint" role="status">
          {boardStatus === "saving" && "Saving…"}
          {boardStatus === "saved" && "Board saved"}
          {boardStatus === "error" && "The board couldn't be saved. Check your connection and move something again."}
        </span>
      </div>
      <p className="muted m-0">
        A standard tri-fold: the centre panel is twice the width of each side. {canEdit
          ? "Drag sections to rearrange them, or use the arrow buttons. Changes save on their own."
          : "Only the project's students can rearrange it."}{" "}
        <strong>Save as PDF</strong> opens your browser's print window: choose “Save as PDF” as the printer. You get a
        one-page board plan, then each section at a size you can print and glue on.
      </p>
      {canEdit && board && !sameBoard(shownBoard, layoutDefault) && (
        <div>
          <button className="btn btn--quiet btn--small btn--wrap" onClick={() => changeBoard(layoutDefault)}>
            Rearrange to match the {plan.data.layouts.find((l) => l.key === layoutKey)?.name ?? "Traditional research"} layout
          </button>
        </div>
      )}
      <PosterBoard
        board={shownBoard}
        sections={plan.data.sections}
        texts={sections}
        graphs={graphs.data ?? []}
        canEdit={canEdit}
        projectTitle={project.title}
        onChange={changeBoard}
      />
      <PosterPrint
        board={shownBoard}
        sections={plan.data.sections}
        texts={sections}
        graphs={graphs.data ?? []}
        projectTitle={project.title}
      />

      <h2>Sections</h2>
      {plan.data.sections.map((section) => {
        const text = sections[section.key] ?? "";
        const words = wordCount(text);
        const over = words > section.target_words * 1.6;
        const under = words > 0 && words < section.target_words * 0.4;
        return (
          <Card
            key={section.key}
            title={section.title}
            aside={
              <span className={`num ${over || under ? "" : "faint"}`} style={{ color: over || under ? "var(--warn)" : undefined }}>
                {words} / ~{section.target_words} words
              </span>
            }
          >
            <p className="muted">{section.purpose}</p>

            <textarea
              readOnly={!canEdit}
              value={text}
              onChange={(e) => {
                setSections({ ...sections, [section.key]: e.target.value });
                setDirty(true);
              }}
              placeholder="Draft this section here."
            />

            <div className="grid-2 mt-4">
              {section.should_add.length > 0 && (
                <div>
                  <div className="faint">Should contain</div>
                  <ul className="tick-list tick-list--arrow">
                    {section.should_add.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              {section.should_remove.length > 0 && (
                <div>
                  <div className="faint">Cut from here</div>
                  <ul className="tick-list tick-list--minus">
                    {section.should_remove.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
              {section.judge_questions.length > 0 && (
                <div>
                  <div className="faint">A judge reading this will ask</div>
                  <ul className="tick-list tick-list--arrow">
                    {section.judge_questions.map((item, i) => (
                      <li key={i}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </Card>
        );
      })}

      <h2>Figures</h2>
      {posterGraphs.length > 0 ? (
        <div className="grid-2">
          {posterGraphs.map((g) => (
            <Card key={g.id} title={g.title}>
              <Chart spec={g} compact />
              {g.caption && <p className="graph__caption">{g.caption}</p>}
            </Card>
          ))}
        </div>
      ) : (
        <p className="muted">
          Your own graphs appear here once you choose <strong>Add to poster</strong> on the{" "}
          <Link to="../graphs">Graphs</Link> page.
        </p>
      )}
      {posterGraphs.length > 0 && (
        <p className="faint">
          Change or remove these on the <Link to="../graphs">Graphs</Link> page.
        </p>
      )}
      <h3>Suggested figures</h3>
      {plan.data.figures.length === 0 ? (
        <Callout tone="note">
          <p className="mb-0">
            Figure suggestions appear once the engine knows what you are measuring. Answer the measurement questions in
            the interview.
          </p>
        </Callout>
      ) : (
        <div className="grid-2">
          {[...plan.data.figures, ...plan.data.visual_assets].map((figure, i) => (
            <Card key={i} title={figure.name} aside={<Pill>{figure.kind}</Pill>}>
              <p className="muted">{figure.why}</p>
              <p className="faint mb-0">
                Place it: {figure.where_on_poster}
              </p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
