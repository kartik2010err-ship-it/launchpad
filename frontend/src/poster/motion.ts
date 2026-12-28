// Whether and how heavily the 3D scenes run. Written for older Safari too:
// no requestIdleCallback there before 2025, MediaQueryList.addEventListener
// only from Safari 14, and WebGL 2 (which three.js needs) only from Safari 15.

export function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** three.js r163+ draws with WebGL 2 only. Without it the still picture shows. */
export function hasWebGL2(): boolean {
  try {
    const canvas = document.createElement("canvas");
    return !!canvas.getContext("webgl2");
  } catch {
    return false;
  }
}

export function isLowPower(): boolean {
  const cores = navigator.hardwareConcurrency || 4;
  return window.matchMedia("(max-width: 720px)").matches || cores <= 4;
}

/** Run `fn` once the page is quiet, but never later than ~400 ms. */
export function whenIdle(fn: () => void): () => void {
  const w = window as Window & {
    requestIdleCallback?: (cb: () => void, opts: { timeout: number }) => number;
    cancelIdleCallback?: (id: number) => void;
  };
  if (w.requestIdleCallback && w.cancelIdleCallback) {
    const id = w.requestIdleCallback(fn, { timeout: 400 });
    return () => w.cancelIdleCallback!(id);
  }
  const id = window.setTimeout(fn, 60);
  return () => window.clearTimeout(id);
}

/** Subscribe to a media query in browsers old and new. */
export function onMediaChange(query: MediaQueryList, listener: () => void): () => void {
  if (query.addEventListener) {
    query.addEventListener("change", listener);
    return () => query.removeEventListener("change", listener);
  }
  query.addListener(listener);
  return () => query.removeListener(listener);
}

/** Renders only while the canvas is on screen and the tab is visible. */
export function visibilityGate(canvas: HTMLCanvasElement): { visible: () => boolean; stop: () => void } {
  let onScreen = true;
  if (typeof IntersectionObserver === "undefined") return { visible: () => !document.hidden, stop: () => {} };
  const io = new IntersectionObserver(([entry]) => (onScreen = entry.isIntersecting));
  io.observe(canvas);
  return { visible: () => onScreen && !document.hidden, stop: () => io.disconnect() };
}
