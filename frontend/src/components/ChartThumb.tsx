import { useMemo, type ReactElement } from "react";
import { prepare, type ChartSpec } from "./Chart";

const W = 160;
const H = 64; // 5:2, matching .chart-thumb aspect-ratio
const PAD = 4;

/** A small, static picture of a graph for cards: the same numbers as the full chart
 * (group means for bar and line, every point for scatter), with no axes or labels. */
export default function ChartThumb({ spec }: { spec: ChartSpec }) {
  const data = useMemo(() => prepare(spec), [spec]);
  const colour = (s: number) => `var(--series-${(s % 4) + 1})`;
  const label = describe(spec, data.xs.length);

  const shapes: ReactElement[] = [];
  if (spec.kind === "scatter") {
    const pts = data.points.flat();
    if (pts.length) {
      const [x0, x1] = extent(pts.map((p) => p.x));
      const [y0, y1] = extent(pts.map((p) => p.y));
      data.points.forEach((ps, s) =>
        ps.forEach((p, i) =>
          shapes.push(
            <circle key={`${s}-${i}`} cx={scale(p.x, x0, x1, PAD, W - PAD)} cy={scale(p.y, y0, y1, H - PAD, PAD)} r={2.4} fill={colour(s)} />,
          ),
        ),
      );
    }
  } else {
    const means = data.stats.flatMap((row) => row.filter(Boolean).map((st) => st!.mean));
    if (means.length) {
      let [y0, y1] = extent(means);
      if (spec.kind === "bar") {
        y0 = Math.min(0, y0);
        y1 = Math.max(0, y1);
      }
      const n = data.xs.length;
      const series = data.stats.length;
      const band = (W - 2 * PAD) / Math.max(1, n);
      const baseline = scale(0, y0, y1, H - PAD, PAD);
      data.stats.forEach((row, s) => {
        if (spec.kind === "bar") {
          const bw = Math.max(2, (band * 0.72) / series - 1);
          row.forEach((st, i) => {
            if (!st) return;
            const x = PAD + band * i + band * 0.14 + s * (bw + 1);
            const y = scale(st.mean, y0, y1, H - PAD, PAD);
            shapes.push(
              <rect key={`${s}-${i}`} x={x} y={Math.min(y, baseline)} width={bw} height={Math.max(1, Math.abs(baseline - y))} rx={1.5} fill={colour(s)} />,
            );
          });
        } else {
          const xVal = (i: number) =>
            data.numericX && n > 1
              ? scale(data.xs[i].value, data.xs[0].value, data.xs[n - 1].value, PAD, W - PAD)
              : PAD + band * i + band / 2;
          const pts = row.map((st, i) => (st ? `${xVal(i).toFixed(1)},${scale(st.mean, y0, y1, H - PAD, PAD).toFixed(1)}` : null)).filter(Boolean);
          shapes.push(<polyline key={`l${s}`} points={pts.join(" ")} fill="none" stroke={colour(s)} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />);
          row.forEach((st, i) => st && shapes.push(<circle key={`${s}-${i}`} cx={xVal(i)} cy={scale(st.mean, y0, y1, H - PAD, PAD)} r={2.2} fill={colour(s)} />));
        }
      });
      if (spec.kind === "bar") shapes.unshift(<line key="base" x1={PAD} x2={W - PAD} y1={baseline} y2={baseline} className="chart-thumb__base" />);
    }
  }

  if (!shapes.length) return <div className="chart-thumb chart-thumb--empty faint">No numbers to plot yet</div>;
  return (
    <svg className="chart-thumb" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      {shapes}
    </svg>
  );
}

function extent(values: number[]): [number, number] {
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  return lo === hi ? [lo - 1, hi + 1] : [lo, hi];
}

function scale(v: number, lo: number, hi: number, a: number, b: number): number {
  return a + ((v - lo) / (hi - lo)) * (b - a);
}

function describe(spec: ChartSpec, groups: number): string {
  const ys = spec.y_columns.map((i) => spec.columns[i]).join(", ");
  const x = spec.x_label || spec.columns[spec.x_column];
  const what = spec.kind === "scatter" ? "Scatter plot" : spec.kind === "line" ? "Line graph" : "Bar graph";
  const extra = spec.kind === "scatter" ? `${spec.rows.length} points` : `${groups} ${groups === 1 ? "group" : "groups"}`;
  return `${what} of ${ys} by ${x}, ${extra}`;
}
