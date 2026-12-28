// Loads the molecule scene lazily and keeps it in step with React props.
// Under reduced motion, or without WebGL, a still drawing stands in.

import { useEffect, useRef, useState, type MutableRefObject } from "react";
import type { MoleculeHandle, Variant } from "./scenes/molecule";
import { isLowPower, prefersReducedMotion } from "./shared";
import { useTheme, type Theme } from "./theme";
import "./shared.css";

const loadScene = () => import("./scenes/molecule");

function hasWebGL(): boolean {
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

// 2D positions for the still drawing, matching the 3D layout's front view.
const STILL: [number, number, number][] = [
  [-1.7, 1.2, 0.95], [-0.2, 2.0, 0.72], [1.4, 1.1, 0.84], [0.0, 0.0, 0.76], [1.6, -0.9, 0.88], [-0.1, -1.9, 0.74], [-1.7, -0.9, 0.9],
];
const STILL_BONDS = [[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 0], [0, 3]];

export function MoleculeStill({ done, variant, theme }: { done: boolean[]; variant: Variant; theme: Theme }) {
  const hero = variant !== "progress";
  const ink = theme === "dark" && !hero ? "#f2f2ee" : "#151515";
  const fills = hero
    ? ["#1e5bff", "#f6f6f1", "#151515", "#f6f6f1", "#1e5bff", "#151515", "#1e5bff"]
    : ["#ffd23f", "#1e5bff", ink, "#ffd23f", "#1e5bff", ink, "#ffd23f"];
  const p = (i: number) => [200 + STILL[i][0] * 72, 200 - STILL[i][1] * 72] as const;
  return (
    <svg viewBox="0 0 400 400" aria-hidden="true">
      {STILL_BONDS.map(([a, b], i) => (
        <line key={i} x1={p(a)[0]} y1={p(a)[1]} x2={p(b)[0]} y2={p(b)[1]} stroke={ink} strokeWidth={done[a] && done[b] ? 12 : 3} opacity={done[a] && done[b] ? 1 : 0.35} />
      ))}
      {STILL.map(([, , r], i) => (
        <circle key={i} cx={p(i)[0]} cy={p(i)[1]} r={r * 50} fill={done[i] ? fills[i] : "none"} stroke={ink} strokeWidth={done[i] ? 4 : 2} strokeDasharray={done[i] ? undefined : "6 6"} />
      ))}
    </svg>
  );
}

export interface MoleculeCanvasProps {
  variant: Variant;
  done?: boolean[];
  next?: number | null;
  /** Names for the hover label, one per atom. */
  labels?: string[];
  onPick?: (index: number) => void;
  handleRef?: MutableRefObject<MoleculeHandle | null>;
  /** Called once the 3D scene is running. */
  onReady?: (handle: MoleculeHandle) => void;
  className?: string;
  label: string;
}

export default function MoleculeCanvas({ variant, done, next = null, labels, onPick, handleRef, onReady, className, label }: MoleculeCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const handle = useRef<MoleculeHandle | null>(null);
  const theme = useTheme();
  const [mode, setMode] = useState<"loading" | "live" | "still">("loading");
  const [tip, setTip] = useState<{ i: number; x: number; y: number } | null>(null);
  const allDone = done ?? Array(7).fill(true);
  const pickRef = useRef(onPick);
  pickRef.current = onPick;

  useEffect(() => {
    if (prefersReducedMotion() || !hasWebGL()) {
      setMode("still");
      return;
    }
    let cancelled = false;
    const start = () =>
      loadScene()
        .then(({ mount }) => {
          if (cancelled || !canvasRef.current) return;
          handle.current = mount(canvasRef.current, {
            lowPower: isLowPower(),
            variant,
            theme,
            done: allDone,
            next,
            onHover: labels ? (i, x, y) => setTip(i === null ? null : { i, x, y }) : undefined,
            onPick: (i) => pickRef.current?.(i),
          });
          if (handleRef) handleRef.current = handle.current;
          setMode("live");
          onReady?.(handle.current);
        })
        .catch(() => setMode("still"));
    // Wait for a quiet moment, but never long: with another scene already
    // animating, the browser may never be fully idle.
    const ric = (window as any).requestIdleCallback as ((fn: () => void, o: { timeout: number }) => number) | undefined;
    const idle = (fn: () => void) => (ric ? ric(fn, { timeout: 400 }) : setTimeout(fn, 60));
    idle(start);
    return () => {
      cancelled = true;
      handle.current?.dispose();
      handle.current = null;
      if (handleRef) handleRef.current = null;
    };
    // The scene is built once per variant; later changes go through update().
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [variant]);

  useEffect(() => {
    handle.current?.update({ done: allDone, next, theme });
  }, [allDone.join(), next, theme]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className={`molecule ${className ?? ""}`} role="img" aria-label={label}>
      {mode !== "live" && (
        <div className="scene-fallback">
          <MoleculeStill done={allDone} variant={variant} theme={theme} />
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
