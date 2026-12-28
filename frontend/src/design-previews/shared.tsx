// Shared pieces for the three landing-page directions. Each direction owns
// its look; this file only decides whether and how heavy a 3D scene runs.

import { useEffect, useRef, useState, type ReactNode } from "react";
import "./shared.css";

export interface SceneOptions {
  /** Phones and low-core laptops get fewer objects and a lower pixel ratio. */
  lowPower: boolean;
}
export type MountScene = (canvas: HTMLCanvasElement, options: SceneOptions) => () => void;

export function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!(canvas.getContext("webgl2") || canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

export function isLowPower(): boolean {
  const cores = navigator.hardwareConcurrency || 4;
  return window.matchMedia("(max-width: 720px)").matches || cores <= 4;
}

/** Share of the page scrolled, 0 to 1. Scenes read this each frame. */
export function scrollProgress(): number {
  const max = document.documentElement.scrollHeight - window.innerHeight;
  return max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
}

/**
 * A canvas that loads its three.js scene only after the page's text is up,
 * and shows `fallback` (a static picture) when motion is reduced or WebGL is
 * missing. The scene module is fetched lazily, so the words and buttons never
 * wait for it.
 */
export function Scene({
  load,
  fallback,
  className,
  label,
}: {
  load: () => Promise<{ mount: MountScene }>;
  fallback: ReactNode;
  className?: string;
  label: string;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [mode, setMode] = useState<"loading" | "live" | "static">("loading");

  useEffect(() => {
    if (prefersReducedMotion() || !hasWebGL()) {
      setMode("static");
      return;
    }
    let dispose: (() => void) | undefined;
    let cancelled = false;
    const start = () =>
      load()
        .then(({ mount }) => {
          if (cancelled || !ref.current) return;
          dispose = mount(ref.current, { lowPower: isLowPower() });
          setMode("live");
        })
        .catch(() => setMode("static"));
    // Let the first paint (text, buttons) happen before any 3D work.
    // Wait for a quiet moment, but never long: with another scene already
    // animating, the browser may never be fully idle.
    const ric = (window as any).requestIdleCallback as ((fn: () => void, o: { timeout: number }) => number) | undefined;
    const idle = (fn: () => void) => (ric ? ric(fn, { timeout: 400 }) : setTimeout(fn, 60));
    idle(start);
    return () => {
      cancelled = true;
      dispose?.();
    };
  }, [load]);

  return (
    <div className={className} role="img" aria-label={label}>
      {mode !== "live" && <div className="scene-fallback">{fallback}</div>}
      <canvas ref={ref} className="scene-canvas" style={{ opacity: mode === "live" ? 1 : 0 }} />
    </div>
  );
}

/** Adds `is-in` to elements with [data-reveal] as they scroll into view. */
export function useReveal(rootClass: string) {
  useEffect(() => {
    const items = document.querySelectorAll(`.${rootClass} [data-reveal]`);
    if (prefersReducedMotion()) {
      items.forEach((el) => el.classList.add("is-in"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            io.unobserve(entry.target);
          }
        }),
      { rootMargin: "0px 0px -10% 0px" },
    );
    items.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [rootClass]);
}

/** Renders only while the canvas is on screen and the tab is visible. */
export function visibilityGate(canvas: HTMLCanvasElement): { visible: () => boolean; stop: () => void } {
  let onScreen = true;
  const io = new IntersectionObserver(([entry]) => (onScreen = entry.isIntersecting));
  io.observe(canvas);
  return { visible: () => onScreen && !document.hidden, stop: () => io.disconnect() };
}

export const SIGN_UP = "https://www.researchcoach.app/sign-in?mode=up";
export const SIGN_IN = "https://www.researchcoach.app/sign-in";
