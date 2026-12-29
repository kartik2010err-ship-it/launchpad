import { DragEvent, useState } from "react";
import type { BoardPanel, Graph, PosterBoard as Board, PosterSectionGuide } from "../api/types";
import { HEADER_KEYS, PANELS, PANEL_NAMES, wordCount } from "../lib/board";
import ChartThumb from "./ChartThumb";

interface Props {
  board: Board;
  sections: PosterSectionGuide[];
  texts: Record<string, string>;
  graphs: Graph[];
  canEdit: boolean;
  projectTitle: string;
  onChange: (next: Board) => void;
}

type Drop = { panel: BoardPanel; index: number } | null;

export default function PosterBoard({ board, sections, texts, graphs, canEdit, projectTitle, onChange }: Props) {
  const [dragging, setDragging] = useState<string | null>(null);
  const [drop, setDrop] = useState<Drop>(null);
  const [announcement, setAnnouncement] = useState("");

  const byKey = new Map(sections.map((s) => [s.key, s]));
  const byGraph = new Map(graphs.map((g) => [g.id, g]));
  const name = (item: string) =>
    item.startsWith("s:") ? byKey.get(item.slice(2))?.title ?? item.slice(2) : `Graph: ${byGraph.get(Number(item.slice(2)))?.title ?? "graph"}`;

  const placed = new Set(PANELS.flatMap((p) => board.panels[p]));
  const offBoard = sections.filter((s) => !HEADER_KEYS.has(s.key) && !placed.has(`s:${s.key}`));

  function move(item: string, panel: BoardPanel, index: number) {
    const next: Board = { panels: { left: [...board.panels.left], centre: [...board.panels.centre], right: [...board.panels.right] } };
    let from: BoardPanel | null = null;
    let fromIndex = -1;
    for (const p of PANELS) {
      const i = next.panels[p].indexOf(item);
      if (i >= 0) {
        from = p;
        fromIndex = i;
        next.panels[p].splice(i, 1);
      }
    }
    const target = next.panels[panel];
    const at = from === panel && fromIndex < index ? index - 1 : index;
    target.splice(Math.max(0, Math.min(at, target.length)), 0, item);
    onChange(next);
    const pos = target.indexOf(item) + 1;
    setAnnouncement(`${name(item)} is now in the ${PANEL_NAMES[panel].toLowerCase()}, position ${pos} of ${target.length}.`);
  }

  function remove(item: string) {
    onChange({
      panels: {
        left: board.panels.left.filter((i) => i !== item),
        centre: board.panels.centre.filter((i) => i !== item),
        right: board.panels.right.filter((i) => i !== item),
      },
    });
    setAnnouncement(`${name(item)} was taken off the board. It's listed under "Not on the board".`);
  }

  function onDragOver(e: DragEvent, panel: BoardPanel, index: number) {
    if (!dragging) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    if (!drop || drop.panel !== panel || drop.index !== index) setDrop({ panel, index });
  }

  function onItemDragOver(e: DragEvent<HTMLLIElement>, panel: BoardPanel, index: number) {
    const box = e.currentTarget.getBoundingClientRect();
    onDragOver(e, panel, e.clientY > box.top + box.height / 2 ? index + 1 : index);
    e.stopPropagation();
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    const item = dragging ?? e.dataTransfer.getData("text/plain");
    if (item && drop) move(item, drop.panel, drop.index);
    setDragging(null);
    setDrop(null);
  }

  const title = (texts.title ?? "").trim() || projectTitle;
  const identity = (texts.identity ?? "").trim();

  return (
    <div className="board-wrap">
      <div className="board" aria-label="Poster board">
        <header className="board__header">
          <div className="board__title">{title}</div>
          {identity && <div className="board__identity">{identity}</div>}
        </header>
        <div className="board__panels">
          {PANELS.map((panel) => {
            const items = board.panels[panel];
            return (
              <section
                key={panel}
                className={`board__panel board__panel--${panel}`}
                aria-label={PANEL_NAMES[panel]}
                onDragOver={(e) => onDragOver(e, panel, items.length)}
                onDrop={onDrop}
              >
                <h3 className="board__panel-name">{PANEL_NAMES[panel]}</h3>
                <ul className="board__items">
                  {items.map((item, index) => {
                    const isGraph = item.startsWith("g:");
                    const text = isGraph ? "" : texts[item.slice(2)] ?? "";
                    const graph = isGraph ? byGraph.get(Number(item.slice(2))) : undefined;
                    const words = wordCount(text);
                    const guide = byKey.get(item.slice(2));
                    const showLine = drop && drop.panel === panel && drop.index === index;
                    return (
                      <li
                        key={item}
                        className={`board__item${isGraph ? " board__item--graph" : ""}${!isGraph && !words ? " board__item--empty" : ""}${dragging === item ? " is-dragging" : ""}${showLine ? " drop-before" : ""}`}
                        draggable={canEdit}
                        onDragStart={(e) => {
                          e.dataTransfer.setData("text/plain", item);
                          e.dataTransfer.effectAllowed = "move";
                          setDragging(item);
                        }}
                        onDragEnd={() => {
                          setDragging(null);
                          setDrop(null);
                        }}
                        onDragOver={(e) => onItemDragOver(e, panel, index)}
                      >
                        <div className="board__item-head">
                          {canEdit && (
                            <span className="board__handle" aria-hidden="true" title="Drag to move">
                              <svg viewBox="0 0 10 16" width="10" height="16">
                                {[3, 8, 13].flatMap((y) => [<circle key={`a${y}`} cx="2.5" cy={y} r="1.4" />, <circle key={`b${y}`} cx="7.5" cy={y} r="1.4" />])}
                              </svg>
                            </span>
                          )}
                          <div className="board__item-name">{name(item)}</div>
                        </div>
                        {isGraph ? (
                          graph ? (
                            <>
                              <ChartThumb spec={graph} />
                              <div className="board__item-meta faint">
                                {graph.kind === "scatter" ? "Scatter plot" : graph.kind === "line" ? "Line graph" : "Bar graph"} · {graph.rows.length}{" "}
                                {graph.rows.length === 1 ? "row" : "rows"}
                              </div>
                            </>
                          ) : (
                            <div className="board__item-meta faint">This graph was deleted.</div>
                          )
                        ) : words ? (
                          <>
                            <div className="board__item-text">{text.trim()}</div>
                            <div className="board__item-meta faint">
                              {words} {words === 1 ? "word" : "words"}
                              {guide ? ` · aim for about ${guide.target_words}` : ""}
                            </div>
                          </>
                        ) : (
                          <div className="board__item-meta">
                            Not drafted yet{guide ? ` · aim for about ${guide.target_words} words` : ""}
                          </div>
                        )}
                        {canEdit && (
                          <div className="board__moves" role="group" aria-label={`Move ${name(item)}`}>
                            <button type="button" aria-label={`Move ${name(item)} up`} disabled={index === 0} onClick={() => move(item, panel, index - 1)}>
                              ↑
                            </button>
                            <button
                              type="button"
                              aria-label={`Move ${name(item)} down`}
                              disabled={index === items.length - 1}
                              onClick={() => move(item, panel, index + 2)}
                            >
                              ↓
                            </button>
                            <button
                              type="button"
                              aria-label={`Move ${name(item)} to the ${PANEL_NAMES[PANELS[PANELS.indexOf(panel) - 1]]?.toLowerCase()}`}
                              disabled={panel === "left"}
                              onClick={() => {
                                const to = PANELS[PANELS.indexOf(panel) - 1];
                                move(item, to, board.panels[to].length);
                              }}
                            >
                              ←
                            </button>
                            <button
                              type="button"
                              aria-label={`Move ${name(item)} to the ${PANEL_NAMES[PANELS[PANELS.indexOf(panel) + 1]]?.toLowerCase()}`}
                              disabled={panel === "right"}
                              onClick={() => {
                                const to = PANELS[PANELS.indexOf(panel) + 1];
                                move(item, to, board.panels[to].length);
                              }}
                            >
                              →
                            </button>
                            {!isGraph && (
                              <button type="button" aria-label={`Take ${name(item)} off the board`} onClick={() => remove(item)}>
                                ×
                              </button>
                            )}
                          </div>
                        )}
                      </li>
                    );
                  })}
                  {drop && drop.panel === panel && drop.index === items.length && <li className="board__drop-end" aria-hidden="true" />}
                </ul>
                {items.length === 0 && <p className="faint board__empty">{canEdit ? "Drag sections here." : "Empty."}</p>}
              </section>
            );
          })}
        </div>
      </div>

      {offBoard.length > 0 && (
        <div className="board__off">
          <h3 className="board__off-title">Not on the board</h3>
          <ul>
            {offBoard.map((s) => (
              <li key={s.key}>
                <span>{s.title}</span>
                {canEdit &&
                  PANELS.map((p) => (
                    <button
                      key={p}
                      type="button"
                      className="btn btn--quiet btn--small"
                      onClick={() => move(`s:${s.key}`, p, board.panels[p].length)}
                    >
                      Add to {p}
                    </button>
                  ))}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="sr-only" aria-live="polite">
        {announcement}
      </p>
    </div>
  );
}
