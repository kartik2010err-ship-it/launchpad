// The seven-atom molecule: one atom per project milestone. The three.js scene
// is fetched only after the page's words are up, so nothing waits for it.
// Under reduced motion, without WebGL 2 (Safari before 15), or if the scene
// fails for any reason, a still drawing of the same molecule stands in.

import { useEffect, useRef, useState, type MutableRefObject } from "react";
import type { MoleculeHandle, Variant } from "./moleculeScene";
import { hasWebGL2, isLowPower, prefersReducedMotion, whenIdle } from "./motion";
import { useTheme, type Theme } from "./theme";

const loadScene = () => import("./moleculeScene");

// Front-view positions for the still drawing, matching the 3D layout.
const STILL: [number, number, number][] = [
  [-1.7, 1.2, 0.95], [-0.2, 2.0, 0.72], [1.4, 1.1, 0.84], [0.0, 0.0, 0.76], [1.6, -0.9, 0.88], [-0.1, -1.9, 0.74], [-1.7, -0.9, 0.9],
];
const STILL_BONDS = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 0], [0, 3]];

export function MoleculeStill({ done, next, variant, theme }: { done: boolean[]; next: number | null; variant: Variant; theme: Theme }) {
  const hero = variant !== "progress";
  const ink = theme === "dark" && !hero ? "#f2f2ee" : "#151515";
  const fills = hero
    ? ["#1e5bff", "#f6f6f1", "#151515", "#f6f6f1", "#1e5bff", "#151515", "#1e5bff"]
    : ["#ffd23f", "#1e5bff", ink, "#ffd23f", "#1e5bff", ink, "#ffd23f"];
  const p = (i: number) => [200 + STILL[i][0] * 72, 200 - STILL[i][1] * 72] as const;
  return (
    <svg viewBox="0 0 400 400" aria-hidden="true" focusable="false">
      {STILL_BONDS.map(([a, b], i) => (
        <line key={i} x1={p(a)[0]} y1={p(a)[1]} x2={p(b)[0]} y2={p(b)[1]} stroke={ink} strokeWidth={done[a] && done[b] ? 12 : 3} opacity={done[a] && done[b] ? 1 : 0.35} />
      ))}
      {next !== null && !done[next] && (
        <circle cx={p(next)[0]} cy={p(next)[1]} r={STILL[next][2] * 50 + 14} fill="none" stroke="#ffd23f" strokeWidth={10} />
      )}
      {STILL.map(([, , r], i) => (
        <circle key={i} cx={p(i)[0]} cy={p(i)[1]} r={r * 50} fill={done[i] ? fills[i] : "none"} stroke={ink} strokeWidth={done[i] ? 4 : 2} strokeDasharray={done[i] ? undefined : "6 6"} />
      ))}
    </svg>
  );
}

export interface MoleculeProps {
  variant: Variant;
  /** Seven flags, in milestone order. Omitted: every atom built (the landing page). */
  done?: boolean[];
  next?: number | null;
  /** Hover label for each atom. */
  labels?: string[];
  onPick?: (index: number) => void;
  handleRef?: MutableRefObject<MoleculeHandle | null>;
  onReady?: (handle: MoleculeHandle) => void;
  className?: string;
  /** What the picture shows, for screen readers. */
  label: string;
}

export default function Molecule({ variant, done, next = null, labels, onPick, handleRef, onReady, className, label }: MoleculeProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handle = useRef<MoleculeHandle | null>(null);
  const theme = useTheme();
  const [mode, setMode] = useState<"loading" | "live" | "still">("loading");
  const [tip, setTip] = useState<{ i: number; x: number; y: number } | null>(null);
  const flags = done ?? Array(7).fill(true);
  const pickRef = useRef(onPick);
  pickRef.current = onPick;
  const readyRef = useRef(onReady);
  readyRef.current = onReady;

  useEffect(() => {
    if (prefersReducedMotion() || !hasWebGL2()) {
      setMode("still");
      return;
    }
    let cancelled = false;
    const cancelIdle = whenIdle(() => {
      loadScene()
        .then(({ mount }) => {
          if (cancelled || !canvasRef.current) return;
          handle.current = mount(canvasRef.current, {
            lowPower: isLowPower(),
            variant,
            theme,
            done: flags,
            next,
            onHover: labels ? (i, x, y) => setTip(i === null ? null : { i, x, y }) : undefined,
            onPick: (i) => pickRef.current?.(i),
          });
          if (handleRef) handleRef.current = handle.current;
          setMode("live");
          readyRef.current?.(handle.current);
        })
        .catch(() => setMode("still"));
    });
    return () => {
      cancelled = true;
      cancelIdle();
      handle.current?.dispose();
      handle.current = null;
      if (handleRef) handleRef.current = null;
    };
    // Built once per variant; later changes go through update().
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [variant]);

  useEffect(() => {
    handle.current?.update({ done: flags, next, theme });
  }, [flags.join(), next, theme]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className={`molecule ${className ?? ""}`} role="img" aria-label={label} data-mode={mode}>
      {mode !== "live" && (
        <div className="scene-fallback">
          <MoleculeStill done={flags} next={next} variant={variant} theme={theme} />
        </div>
      )}
      <canvas ref={canvasRef} className="scene-canvas" style={{ opacity: mode === "live" ? 1 : 0 }} />
      {tip && labels && (
        <span className="molecule__tip" style={{ left: tip.x, top: tip.y }} aria-hidden="true">
          {labels[tip.i]}
        </span>
      )}
    </div>
  );
}
