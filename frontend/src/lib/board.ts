import type { BoardPanel, Graph, PosterBoard } from "../api/types";

export const PANELS: BoardPanel[] = ["left", "centre", "right"];
export const PANEL_NAMES: Record<BoardPanel, string> = { left: "Left panel", centre: "Centre panel", right: "Right panel" };

/** Title and student/school run across the top of the board, not in a panel. */
export const HEADER_KEYS = new Set(["title", "identity"]);

// Where each standard section goes on a tri-fold board, by layout. Anything
// not listed goes to the right panel.
const TRADITIONAL: Record<string, BoardPanel> = {
  question: "left",
  background: "left",
  hypothesis: "left",
  variables: "left",
  problem: "left",
  requirements: "left",
  constraints: "left",
  existing: "left",
  materials: "centre",
  methods: "centre",
  setup: "centre",
  results: "centre",
  graphs: "centre",
  stats: "centre",
  alternatives: "centre",
  prototype: "centre",
  testing: "centre",
  iterations: "centre",
};

const RESULTS_FIRST: Record<string, BoardPanel> = {
  question: "left",
  background: "left",
  hypothesis: "left",
  variables: "left",
  materials: "left",
  methods: "left",
  setup: "left",
  problem: "left",
  requirements: "left",
  constraints: "left",
  existing: "left",
  alternatives: "left",
  results: "centre",
  graphs: "centre",
  stats: "centre",
  conclusion: "centre",
  testing: "centre",
  final: "centre",
};

const PROCESS: Record<string, BoardPanel> = {
  problem: "left",
  requirements: "left",
  constraints: "left",
  existing: "left",
  alternatives: "left",
  question: "left",
  background: "left",
  hypothesis: "left",
  prototype: "centre",
  testing: "centre",
  results: "centre",
  graphs: "centre",
  iterations: "centre",
  methods: "centre",
  materials: "centre",
  stats: "centre",
};

const BY_LAYOUT: Record<string, Record<string, BoardPanel>> = {
  traditional: TRADITIONAL,
  results_first: RESULTS_FIRST,
  process: PROCESS,
};

export function defaultBoard(sectionKeys: string[], layoutKey: string | null, graphs: Graph[]): PosterBoard {
  const map = BY_LAYOUT[layoutKey ?? ""] ?? TRADITIONAL;
  const panels: Record<BoardPanel, string[]> = { left: [], centre: [], right: [] };
  for (const key of sectionKeys) {
    if (HEADER_KEYS.has(key)) continue;
    panels[map[key] ?? "right"].push(`s:${key}`);
  }
  // Graphs sit right after the Graphs (or Results) section in the centre.
  const anchor = Math.max(panels.centre.indexOf("s:graphs"), panels.centre.indexOf("s:results"));
  const graphItems = graphs.filter((g) => g.on_poster).map((g) => `g:${g.id}`);
  panels.centre.splice(anchor >= 0 ? anchor + 1 : panels.centre.length, 0, ...graphItems);
  return { panels };
}

/**
 * Bring a saved board up to date: drop sections the plan no longer has and
 * graphs taken off the poster; place graphs newly added to the poster in the
 * centre panel. Sections the student took off the board stay off.
 */
export function reconcile(board: PosterBoard, sectionKeys: string[], graphs: Graph[]): PosterBoard {
  const sections = new Set(sectionKeys);
  const onPoster = new Set(graphs.filter((g) => g.on_poster).map((g) => g.id));
  const keep = (item: string) =>
    item.startsWith("s:") ? sections.has(item.slice(2)) && !HEADER_KEYS.has(item.slice(2)) : onPoster.has(Number(item.slice(2)));
  const panels = {
    left: (board.panels.left ?? []).filter(keep),
    centre: (board.panels.centre ?? []).filter(keep),
    right: (board.panels.right ?? []).filter(keep),
  };
  const placed = new Set([...panels.left, ...panels.centre, ...panels.right]);
  for (const id of onPoster) if (!placed.has(`g:${id}`)) panels.centre.push(`g:${id}`);
  return { panels };
}

export function sameBoard(a: PosterBoard, b: PosterBoard): boolean {
  return PANELS.every((p) => a.panels[p].join("|") === b.panels[p].join("|"));
}

export function wordCount(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}
