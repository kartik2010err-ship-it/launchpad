import { KeyboardEvent, PointerEvent, ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { asNumber } from "../lib/csv";

export type ChartKind = "bar" | "line" | "scatter";

export interface ChartSpec {
  title: string;
  kind: ChartKind;
  columns: string[];
  rows: string[][];
  x_column: number;
  y_columns: number[];
  x_label?: string | null;
  y_label?: string | null;
}

interface Stat {
  mean: number;
  sd: number | null;
  n: number;
}

interface Prepared {
  series: string[];
  /** Ordered x positions: category labels, or numbers for a numeric axis. */
  xs: { label: string; value: number }[];
  numericX: boolean;
  /** stats[series][x] for bar and line. */
  stats: (Stat | null)[][];
  /** Raw points per series for scatter. */
  points: { x: number; y: number; row: number }[][];
  grouped: boolean;
  skipped: number;
}

// ------------------------------------------------------------------ data -- //

function stat(values: number[]): Stat {
  const n = values.length;
  const mean = values.reduce((a, b) => a + b, 0) / n;
  const sd = n > 1 ? Math.sqrt(values.reduce((a, v) => a + (v - mean) ** 2, 0) / (n - 1)) : null;
  return { mean, sd, n };
}

export function prepare(spec: ChartSpec): Prepared {
  const { rows, x_column: xc, y_columns: ycs, kind } = spec;
  const series = ycs.map((i) => spec.columns[i]);
  let skipped = 0;

  if (kind === "scatter") {
    const points = ycs.map((yc) => {
      const out: { x: number; y: number; row: number }[] = [];
      rows.forEach((r, row) => {
        const x = asNumber(r[xc]);
        const y = asNumber(r[yc]);
        if (x === null || y === null) {
          if ((r[yc] ?? "") !== "" || (r[xc] ?? "") !== "") skipped++;
          return;
        }
        out.push({ x, y, row });
      });
      return out;
    });
    return { series, xs: [], numericX: true, stats: [], points, grouped: false, skipped };
  }

  // Bar and line: group rows that share an x value (repeated trials).
  const numericX = kind === "line" && rows.every((r) => (r[xc] ?? "") === "" || asNumber(r[xc]) !== null);
  const order: string[] = [];
  const index = new Map<string, number>();
  for (const r of rows) {
    const raw = r[xc] ?? "";
    if (raw === "") continue;
    const key = numericX ? String(asNumber(raw)) : raw;
    if (!index.has(key)) {
      index.set(key, order.length);
      order.push(key);
    }
  }
  let xs = order.map((label) => ({ label, value: numericX ? Number(label) : 0 }));
  if (numericX) xs = [...xs].sort((a, b) => a.value - b.value);
  else xs = xs.map((x, i) => ({ ...x, value: i }));
  const position = new Map(xs.map((x, i) => [x.label, i]));

  let grouped = false;
  const stats = ycs.map((yc) => {
    const buckets: number[][] = xs.map(() => []);
    for (const r of rows) {
      const raw = r[xc] ?? "";
      if (raw === "") continue;
      const key = numericX ? String(asNumber(raw)) : raw;
      const y = asNumber(r[yc]);
      if (y === null) {
        if ((r[yc] ?? "") !== "") skipped++;
        continue;
      }
      buckets[position.get(key)!].push(y);
    }
    return buckets.map((b) => {
      if (!b.length) return null;
      if (b.length > 1) grouped = true;
      return stat(b);
    });
  });
  return { series, xs, numericX, stats, points: [], grouped, skipped };
}

// ---------------------------------------------------------------- scales -- //

function niceStep(span: number, count: number): number {
  const raw = span / Math.max(count, 1);
  const pow = 10 ** Math.floor(Math.log10(raw));
  const unit = raw / pow;
  return (unit <= 1 ? 1 : unit <= 2 ? 2 : unit <= 2.5 ? 2.5 : unit <= 5 ? 5 : 10) * pow;
}

function niceDomain(min: number, max: number, count = 5): { lo: number; hi: number; ticks: number[] } {
  if (min === max) {
    const pad = Math.abs(min) || 1;
    min -= pad / 2;
    max += pad / 2;
  }
  const step = niceStep(max - min, count);
  const lo = Math.floor(min / step) * step;
  const hi = Math.ceil(max / step) * step;
  const ticks: number[] = [];
  for (let v = lo; v <= hi + step / 2; v += step) ticks.push(Number(v.toPrecision(12)));
  return { lo, hi, ticks };
}

function tickLabel(v: number, axisMax: number): string {
  if (Math.abs(axisMax) >= 10000) {
    return new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(v);
  }
  return new Intl.NumberFormat(undefined, { maximumFractionDigits: 6 }).format(v);
}

export function formatValue(v: number): string {
  if (Math.abs(v) >= 1000) return new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 }).format(v);
  return new Intl.NumberFormat(undefined, { maximumSignificantDigits: 4 }).format(v);
}

function fit(label: string, px: number): string {
  const chars = Math.max(3, Math.floor(px / 6.8));
  return label.length > chars ? label.slice(0, chars - 1) + "…" : label;
}

// ------------------------------------------------------------- rendering -- //

interface Tip {
  x: number;
  y: number;
  heading: string;
  lines: { slot: number; value: string; name: string; extra?: string }[];
}

function useWidth<T extends HTMLElement>(): [React.RefObject<T>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

/** A bar whose data end is rounded (4px) and whose baseline end is square. */
function barPath(x: number, w: number, yBase: number, yEnd: number): string {
  const r = Math.min(4, w / 2, Math.abs(yBase - yEnd));
  if (yEnd <= yBase) {
    return `M${x},${yBase}V${yEnd + r}Q${x},${yEnd} ${x + r},${yEnd}H${x + w - r}Q${x + w},${yEnd} ${x + w},${yEnd + r}V${yBase}Z`;
  }
  return `M${x},${yBase}V${yEnd - r}Q${x},${yEnd} ${x + r},${yEnd}H${x + w - r}Q${x + w},${yEnd} ${x + w},${yEnd - r}V${yBase}Z`;
}

export default function Chart({
  spec,
  compact = false,
  fixedWidth,
}: {
  spec: ChartSpec;
  compact?: boolean;
  /** Draw at this width instead of measuring the container (printing). */
  fixedWidth?: number;
}) {
  const data = useMemo(() => prepare(spec), [spec]);
  const [wrapRef, measured] = useWidth<HTMLDivElement>();
  const width = fixedWidth ?? measured;
  const [tip, setTip] = useState<Tip | null>(null);
  const [showTable, setShowTable] = useState(false);
  const [crossX, setCross] = useState<number | null>(null);
  const [cursor, setCursor] = useState(0);

  const height = Math.round(Math.min(compact ? 300 : 380, Math.max(220, width * 0.58)));
  const { kind } = spec;
  const series = data.series;
  const xName = spec.x_label || spec.columns[spec.x_column];
  const yName = spec.y_label || (series.length === 1 ? series[0] : "Value");

  // y extent
  const yValues: number[] = [];
  if (kind === "scatter") data.points.forEach((ps) => ps.forEach((p) => yValues.push(p.y)));
  else
    data.stats.forEach((s) =>
      s.forEach((st) => {
        if (!st) return;
        yValues.push(st.mean);
        if (st.sd !== null) yValues.push(st.mean - st.sd, st.mean + st.sd);
      }),
    );
  if (!yValues.length) {
    return <p className="muted">There are no numbers to plot in the chosen columns.</p>;
  }
  let yMin = Math.min(...yValues);
  let yMax = Math.max(...yValues);
  if (kind === "bar") {
    yMin = Math.min(0, yMin);
    yMax = Math.max(0, yMax);
  }
  const yDom = niceDomain(yMin, yMax, height < 260 ? 4 : 5);
  const longestTick = Math.max(...yDom.ticks.map((t) => tickLabel(t, yDom.hi).length));
  const m = { top: 12, right: 16, bottom: 46, left: Math.max(44, longestTick * 7.2 + 26) };
  const pw = width - m.left - m.right;
  const ph = height - m.top - m.bottom;
  const sy = (v: number) => m.top + ph - ((v - yDom.lo) / (yDom.hi - yDom.lo)) * ph;

  // x scale
  let xDom: { lo: number; hi: number; ticks: number[] } | null = null;
  if (kind === "scatter") {
    const xv = data.points.flatMap((ps) => ps.map((p) => p.x));
    xDom = niceDomain(Math.min(...xv), Math.max(...xv), Math.max(2, Math.floor(pw / 90)));
  } else if (data.numericX && data.xs.length) {
    xDom = niceDomain(data.xs[0].value, data.xs[data.xs.length - 1].value, Math.max(2, Math.floor(pw / 90)));
  }
  const band = data.xs.length ? pw / data.xs.length : pw;
  const sx = (v: number, i: number) =>
    xDom ? m.left + ((v - xDom.lo) / (xDom.hi - xDom.lo)) * pw : m.left + band * i + band / 2;

  const markCount = kind === "scatter" ? data.points.reduce((a, p) => a + p.length, 0) : data.xs.length * series.length;
  const focusable = markCount <= 80;

  function place(e: { clientX: number; clientY: number } | null, px: number, py: number) {
    if (e && wrapRef.current) {
      const box = wrapRef.current.getBoundingClientRect();
      return { x: e.clientX - box.left, y: e.clientY - box.top };
    }
    return { x: px, y: py };
  }

  function statLines(i: number) {
    return series
      .map((name, s) => {
        const st = data.stats[s][i];
        if (!st) return null;
        return {
          slot: s,
          value: formatValue(st.mean),
          name,
          extra: st.n > 1 ? `mean of ${st.n}${st.sd !== null ? `, SD ${formatValue(st.sd)}` : ""}` : undefined,
        };
      })
      .filter(Boolean) as Tip["lines"];
  }

  // ------------------------------------------------------------- marks -- //
  const marks: ReactNode[] = [];
  const overlays: ReactNode[] = [];
  const keyFor = (s: number) => `var(--series-${s + 1})`;

  if (kind === "bar") {
    const gap = 2;
    const barW = Math.min(24, (band * 0.72 - gap * (series.length - 1)) / series.length);
    const groupW = barW * series.length + gap * (series.length - 1);
    const base = sy(0);
    data.xs.forEach((x, i) => {
      const left = m.left + band * i + (band - groupW) / 2;
      series.forEach((name, s) => {
        const st = data.stats[s][i];
        if (!st) return;
        const bx = left + s * (barW + gap);
        const top = sy(st.mean);
        marks.push(
          <path key={`b${s}-${i}`} d={barPath(bx, barW, base, top)} fill={keyFor(s)} className="chart__bar" />,
        );
        if (st.sd !== null && st.sd > 0) {
          const cx = bx + barW / 2;
          const y1 = sy(st.mean - st.sd);
          const y2 = sy(st.mean + st.sd);
          marks.push(
            <g key={`e${s}-${i}`} className="chart__err">
              <line x1={cx} x2={cx} y1={y1} y2={y2} />
              <line x1={cx - 4} x2={cx + 4} y1={y1} y2={y1} />
              <line x1={cx - 4} x2={cx + 4} y1={y2} y2={y2} />
            </g>,
          );
        }
        if (series.length === 1 && data.xs.length <= 12) {
          // One number at each bar's tip, so the values survive print (no hover on paper).
          const up = st.mean >= 0;
          const reach = st.sd !== null ? sy(st.mean + (up ? st.sd : -st.sd)) : top;
          marks.push(
            <text
              key={`v${i}`}
              x={bx + barW / 2}
              y={up ? Math.min(top, reach) - 6 : Math.max(top, reach) + 14}
              textAnchor="middle"
              className="chart__value"
            >
              {formatValue(st.mean)}
            </text>,
          );
        }
        const show = (e: PointerEvent | null) => {
          const p = place(e, bx + barW / 2, top);
          setTip({ ...p, heading: x.label, lines: statLines(i).filter((l) => l.slot === s) });
        };
        overlays.push(
          <rect
            key={`h${s}-${i}`}
            x={bx - gap}
            y={m.top}
            width={barW + gap * 2}
            height={ph}
            className="chart__hit"
            role={focusable ? "img" : undefined}
            tabIndex={focusable ? 0 : undefined}
            aria-label={focusable ? `${x.label}, ${name}: ${formatValue(st.mean)}${st.n > 1 ? ` (mean of ${st.n})` : ""}` : undefined}
            onPointerMove={show}
            onPointerLeave={() => setTip(null)}
            onFocus={() => show(null)}
            onBlur={() => setTip(null)}
          />,
        );
      });
    });
  }

  if (kind === "line") {
    series.forEach((_, s) => {
      const pts = data.xs
        .map((x, i) => (data.stats[s][i] ? [sx(x.value, i), sy(data.stats[s][i]!.mean)] : null))
        .filter(Boolean) as number[][];
      if (!pts.length) return;
      data.xs.forEach((x, i) => {
        const st = data.stats[s][i];
        if (!st || st.sd === null || st.sd === 0) return;
        const cx = sx(x.value, i);
        marks.push(
          <g key={`e${s}-${i}`} className="chart__err">
            <line x1={cx} x2={cx} y1={sy(st.mean - st.sd)} y2={sy(st.mean + st.sd)} />
          </g>,
        );
      });
      marks.push(
        <path
          key={`l${s}`}
          d={pts.map((p, i) => `${i ? "L" : "M"}${p[0]},${p[1]}`).join("")}
          fill="none"
          stroke={keyFor(s)}
          className="chart__line"
        />,
      );
      if (pts.length <= 40) {
        pts.forEach((p, i) =>
          marks.push(<circle key={`d${s}-${i}`} cx={p[0]} cy={p[1]} r={4} fill={keyFor(s)} className="chart__dot" />),
        );
      }
    });
    const nearest = (px: number) => {
      let best = 0;
      data.xs.forEach((x, i) => {
        if (Math.abs(sx(x.value, i) - px) < Math.abs(sx(data.xs[best].value, best) - px)) best = i;
      });
      return best;
    };
    const showAt = (i: number, e: PointerEvent | null) => {
      const px = sx(data.xs[i].value, i);
      const p = place(e, px, m.top + 10);
      setTip({ ...p, heading: `${xName}: ${data.xs[i].label}`, lines: statLines(i) });
      setCross(px);
    };
    overlays.push(
      <rect
        key="cross"
        x={m.left}
        y={m.top}
        width={pw}
        height={ph}
        className="chart__hit"
        tabIndex={0}
        role="slider"
        aria-label={`${spec.title}: points along ${xName}`}
        aria-valuemin={0}
        aria-valuemax={Math.max(0, data.xs.length - 1)}
        aria-valuenow={cursor}
        aria-valuetext={
          data.xs[cursor]
            ? `${xName} ${data.xs[cursor].label}: ` +
              statLines(cursor)
                .map((l) => `${l.name} ${l.value}`)
                .join(", ")
            : undefined
        }
        onPointerMove={(e) => {
          const box = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
          showAt(nearest(e.clientX - box.left), e);
        }}
        onPointerLeave={() => {
          setTip(null);
          setCross(null);
        }}
        onFocus={() => showAt(cursor, null)}
        onBlur={() => {
          setTip(null);
          setCross(null);
        }}
        onKeyDown={(e: KeyboardEvent) => {
          const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[e.key];
          const jump = e.key === "Home" ? -cursor : e.key === "End" ? data.xs.length - 1 - cursor : step;
          if (jump === undefined) return;
          e.preventDefault();
          const next = Math.min(data.xs.length - 1, Math.max(0, cursor + jump));
          setCursor(next);
          showAt(next, null);
        }}
      />,
    );
  }

  if (kind === "scatter") {
    data.points.forEach((ps, s) =>
      ps.forEach((p, i) =>
        marks.push(
          <circle key={`p${s}-${i}`} cx={sx(p.x, 0)} cy={sy(p.y)} r={4} fill={keyFor(s)} className="chart__dot" />,
        ),
      ),
    );
    overlays.push(
      <rect
        key="near"
        x={m.left}
        y={m.top}
        width={pw}
        height={ph}
        className="chart__hit"
        onPointerMove={(e) => {
          const box = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect();
          const px = e.clientX - box.left;
          const py = e.clientY - box.top;
          let best: { s: number; p: { x: number; y: number; row: number }; d: number } | null = null;
          data.points.forEach((ps, s) =>
            ps.forEach((p) => {
              const d = Math.hypot(sx(p.x, 0) - px, sy(p.y) - py);
              if (d <= 24 && (!best || d < best.d)) best = { s, p, d };
            }),
          );
          if (!best) return setTip(null);
          const b = best as { s: number; p: { x: number; y: number; row: number } };
          setTip({
            ...place(e, 0, 0),
            heading: `${xName}: ${formatValue(b.p.x)}`,
            lines: [{ slot: b.s, value: formatValue(b.p.y), name: series[b.s], extra: `row ${b.p.row + 2} of the file` }],
          });
        }}
        onPointerLeave={() => setTip(null)}
      />,
    );
  }

  // ------------------------------------------------------------- axes -- //
  const xTicks: ReactNode[] = [];
  if (xDom) {
    xDom.ticks.forEach((t) =>
      xTicks.push(
        <text key={`xt${t}`} x={sx(t, 0)} y={m.top + ph + 18} textAnchor="middle" className="chart__tick">
          {tickLabel(t, xDom!.hi)}
        </text>,
      ),
    );
  } else {
    const every = Math.max(1, Math.ceil((data.xs.length * 34) / pw));
    data.xs.forEach((x, i) => {
      if (i % every) return;
      xTicks.push(
        <text key={`xc${i}`} x={sx(0, i)} y={m.top + ph + 18} textAnchor="middle" className="chart__tick">
          {fit(x.label, band * every - 6)}
        </text>,
      );
    });
  }

  const description =
    `${kind === "bar" ? "Bar" : kind === "line" ? "Line" : "Scatter"} graph of ${series.join(", ")} ` +
    `against ${xName}.` +
    (data.grouped ? " Values are means of repeated rows; error bars show one standard deviation." : "");

  return (
    <figure className="chart" aria-label={spec.title}>
      {series.length > 1 && (
        <ul className="chart__legend" aria-label="Key">
          {series.map((name, s) => (
            <li key={name}>
              <svg width="18" height="10" aria-hidden="true">
                {kind === "line" ? (
                  <line x1="1" x2="17" y1="5" y2="5" stroke={keyFor(s)} strokeWidth="2" strokeLinecap="round" />
                ) : kind === "bar" ? (
                  <rect x="4" y="0" width="10" height="10" rx="2" fill={keyFor(s)} />
                ) : (
                  <circle cx="9" cy="5" r="4" fill={keyFor(s)} />
                )}
              </svg>
              {name}
            </li>
          ))}
        </ul>
      )}
      <div className="chart__plot" ref={wrapRef}>
        <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="group" aria-label={description}>
          <title>{description}</title>
          {yDom.ticks.map((t) => (
            <g key={`y${t}`}>
              <line x1={m.left} x2={m.left + pw} y1={sy(t)} y2={sy(t)} className="chart__grid" />
              <text x={m.left - 8} y={sy(t) + 4} textAnchor="end" className="chart__tick">
                {tickLabel(t, yDom.hi)}
              </text>
            </g>
          ))}
          {kind === "bar" && <line x1={m.left} x2={m.left + pw} y1={sy(0)} y2={sy(0)} className="chart__axis" />}
          {crossX !== null && <line x1={crossX} x2={crossX} y1={m.top} y2={m.top + ph} className="chart__cross" />}
          {marks}
          {xTicks}
          <text x={m.left + pw / 2} y={height - 6} textAnchor="middle" className="chart__axis-label">
            {fit(xName, pw)}
          </text>
          <text
            transform={`translate(13 ${m.top + ph / 2}) rotate(-90)`}
            textAnchor="middle"
            className="chart__axis-label"
          >
            {fit(yName, ph)}
          </text>
          {overlays}
        </svg>
        {tip && (
          <div
            className="chart__tip"
            role="status"
            style={{ left: Math.min(Math.max(tip.x + 12, 0), width - 190), top: Math.max(tip.y - 12, 0) }}
          >
            <div className="chart__tip-head">{tip.heading}</div>
            {tip.lines.map((l) => (
              <div key={l.slot} className="chart__tip-row">
                <span className="chart__tip-key" style={{ background: keyFor(l.slot) }} aria-hidden="true" />
                <strong className="num">{l.value}</strong> <span>{l.name}</span>
                {l.extra && <div className="chart__tip-extra">{l.extra}</div>}
              </div>
            ))}
          </div>
        )}
      </div>
      {(data.grouped || data.skipped > 0) && (
        <figcaption className="chart__note">
          {data.grouped &&
            "Where several rows share the same x value, the graph shows their mean; error bars show ±1 standard deviation. "}
          {data.skipped > 0 &&
            `${data.skipped} cell${data.skipped === 1 ? " wasn't a number and was" : "s weren't numbers and were"} left out.`}
        </figcaption>
      )}
      {!compact && (
        <>
          <button
            type="button"
            className="btn btn--quiet btn--small chart__table-toggle"
            aria-expanded={showTable}
            onClick={() => setShowTable(!showTable)}
          >
            {showTable ? "Hide the numbers" : "Show the numbers"}
          </button>
          {showTable && <ChartTable spec={spec} data={data} xName={xName} />}
        </>
      )}
    </figure>
  );
}

function ChartTable({ spec, data, xName }: { spec: ChartSpec; data: Prepared; xName: string }) {
  if (spec.kind === "scatter") {
    const shown = spec.rows.slice(0, 200);
    return (
      <div className="chart__table">
        <table>
          <thead>
            <tr>
              <th scope="col">{xName}</th>
              {data.series.map((name) => (
                <th scope="col" key={name}>
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={i}>
                <td className="num">{r[spec.x_column]}</td>
                {spec.y_columns.map((c) => (
                  <td className="num" key={c}>
                    {r[c]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {spec.rows.length > shown.length && (
          <p className="faint">Showing the first {shown.length} of {spec.rows.length} rows.</p>
        )}
      </div>
    );
  }
  return (
    <div className="chart__table">
      <table>
        <thead>
          <tr>
            <th scope="col">{xName}</th>
            {data.series.map((name) =>
              data.grouped ? (
                <th scope="col" key={name}>
                  {name} <span className="faint">mean · SD · n</span>
                </th>
              ) : (
                <th scope="col" key={name}>
                  {name}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {data.xs.map((x, i) => (
            <tr key={x.label}>
              <th scope="row">{x.label}</th>
              {data.series.map((name, s) => {
                const st = data.stats[s][i];
                return (
                  <td className="num" key={name}>
                    {!st
                      ? "—"
                      : data.grouped
                        ? `${formatValue(st.mean)} · ${st.sd === null ? "—" : formatValue(st.sd)} · ${st.n}`
                        : formatValue(st.mean)}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
