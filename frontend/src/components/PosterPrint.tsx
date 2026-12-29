import { createPortal } from "react-dom";
import type { Graph, PosterBoard, PosterSectionGuide } from "../api/types";
import { PANELS, PANEL_NAMES } from "../lib/board";
import Chart from "./Chart";

interface Props {
  board: PosterBoard;
  sections: PosterSectionGuide[];
  texts: Record<string, string>;
  graphs: Graph[];
  projectTitle: string;
}

/**
 * What "Save as PDF" prints: a one-page plan of the board, then every
 * drafted section and graph in board order, large enough to print and glue
 * onto a real tri-fold. Hidden on screen; shown only when printing the poster.
 */
export default function PosterPrint({ board, sections, texts, graphs, projectTitle }: Props) {
  const byKey = new Map(sections.map((s) => [s.key, s]));
  const byGraph = new Map(graphs.map((g) => [g.id, g]));
  const title = (texts.title ?? "").trim() || projectTitle;
  const identity = (texts.identity ?? "").trim();
  const label = (item: string) =>
    item.startsWith("s:") ? byKey.get(item.slice(2))?.title ?? item.slice(2) : byGraph.get(Number(item.slice(2)))?.title ?? "Graph";
  const filled = (item: string) =>
    item.startsWith("g:") ? byGraph.has(Number(item.slice(2))) : Boolean((texts[item.slice(2)] ?? "").trim());
  const skipped = PANELS.flatMap((p) => board.panels[p]).filter((i) => !filled(i));

  return createPortal(
    <div className="poster-print">
      <section className="pp-plan">
        <div className="pp-plan__kicker">Board plan</div>
        <h1 className="pp-plan__title">{title}</h1>
        {identity && <div className="pp-plan__identity">{identity}</div>}
        <div className="pp-plan__board">
          {PANELS.map((p) => (
            <div key={p} className={`pp-plan__panel pp-plan__panel--${p}`}>
              <div className="pp-plan__panel-name">{PANEL_NAMES[p]}</div>
              <ol>
                {board.panels[p].map((item) => (
                  <li key={item} className={filled(item) ? undefined : "pp-plan__empty"}>
                    {label(item)}
                    {!filled(item) && " (not drafted)"}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
        {skipped.length > 0 && (
          <p className="pp-plan__note">
            Sections marked “not drafted” have no text yet and are left out of the pages that follow.
          </p>
        )}
      </section>

      <section className="pp-sheet">
        <h1 className="pp-title">{title}</h1>
        {identity && <div className="pp-identity">{identity}</div>}
      </section>

      {PANELS.flatMap((p) =>
        board.panels[p].filter(filled).map((item) => {
          if (item.startsWith("g:")) {
            const g = byGraph.get(Number(item.slice(2)))!;
            return (
              <section key={item} className="pp-block">
                <div className="pp-block__where">{PANEL_NAMES[p]}</div>
                <h2>{g.title}</h2>
                <Chart spec={g} compact fixedWidth={680} />
                {g.caption && <p className="pp-caption">{g.caption}</p>}
              </section>
            );
          }
          const key = item.slice(2);
          return (
            <section key={item} className="pp-block">
              <div className="pp-block__where">{PANEL_NAMES[p]}</div>
              <h2>{byKey.get(key)?.title ?? key}</h2>
              <div className="pp-text">{texts[key]}</div>
            </section>
          );
        }),
      )}
    </div>,
    document.body,
  );
}
