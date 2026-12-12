"use client";

import { useEffect, useRef, useState } from "react";
import { fmt } from "@/lib/api";
import { riseBars } from "@/motion/kit";

export interface Series { key: string; label: string; color: string }
export interface Group { label: string; values: Record<string, number> }

/** Grouped bars drawn at real pixel size. Hovering a group fades and softens the others. */
export function Bars({ groups, series, height = 220, label }: { groups: Group[]; series: Series[]; height?: number; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(560);
  const [on, setOn] = useState<number | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const sig = JSON.stringify(groups);
  useEffect(() => { if (ref.current) riseBars(ref.current, 60); }, [sig]);

  const top = 22, bottom = 26, left = 36, right = 6;
  const max = Math.max(1, ...groups.flatMap(g => series.map(s => g.values[s.key] || 0)));
  const nice = niceMax(max);
  const ih = height - top - bottom, iw = w - left - right;
  const gw = iw / groups.length;
  const bw = Math.min(46, (gw * 0.7) / series.length);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map(k => Math.round(nice * k));

  return (
    <div className={`chart ${on !== null ? "hovering" : ""}`} ref={ref}>
      <svg width={w} height={height} viewBox={`0 0 ${w} ${height}`} role="img" aria-label={label}>
        <g className="grid">
          {ticks.map(t => {
            const y = top + ih - (t / nice) * ih;
            return <g key={t}><line x1={left} x2={w - right} y1={y} y2={y} /><text x={left - 8} y={y + 4} textAnchor="end">{fmt(t)}</text></g>;
          })}
        </g>
        {groups.map((g, gi) => {
          const x0 = left + gi * gw + (gw - bw * series.length - 4 * (series.length - 1)) / 2;
          return (
            <g key={g.label} onMouseEnter={() => setOn(gi)} onMouseLeave={() => setOn(null)}>
              <rect x={left + gi * gw} y={top} width={gw} height={ih} fill="transparent" />
              {series.map((s, si) => {
                const v = g.values[s.key] || 0, h = (v / nice) * ih, x = x0 + si * (bw + 4), y = top + ih - h;
                return (
                  <g key={s.key} className={`col-g ${on === gi ? "on" : ""}`}>
                    <rect x={x} y={y} width={bw} height={Math.max(h, v ? 1.5 : 0)} rx="2" fill={s.color} />
                    <text className="val" x={x + bw / 2} y={y - 6} textAnchor="middle">{fmt(v)}</text>
                  </g>
                );
              })}
              <text x={left + gi * gw + gw / 2} y={height - 6} textAnchor="middle">{g.label}</text>
            </g>
          );
        })}
      </svg>
      <div className="key" style={{ marginTop: 8 }}>
        {series.map(s => <span key={s.key}><i style={{ background: s.color }} />{s.label}</span>)}
      </div>
    </div>
  );
}

function niceMax(v: number) {
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}
