"use client";

import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import type { ApiError, PickupPoint, PickupRow, Reason, Status } from "@/lib/api";
import { STATUS_TEXT, fmt } from "@/lib/api";
import { choreo, stamp } from "@/motion/kit";
import { Num } from "@/motion/roll";

/** Runs the page entrance once its content is real: shells, then headings, then rows. */
export function useChoreo(ready: boolean, key: string) {
  const ref = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const root = ref.current;
    if (!ready || !root) return;
    choreo(root.querySelectorAll("[data-shell]"), root.querySelectorAll("[data-head]"), root.querySelectorAll("[data-item]"));
  }, [ready, key]);
  return ref;
}

export function Masthead({ tag, meta, title, sub }: { tag: string; meta: ReactNode[]; title: string; sub?: string }) {
  return (
    <header className="mast" data-shell>
      <div className="mast-meta">
        <span className="tag">{tag}</span>
        {meta.filter(Boolean).map((m, i) => <span key={i} className={i ? "dot" : undefined}>{m}</span>)}
      </div>
      <h1>{title}</h1>
      {sub && <p className="sub">{sub}</p>}
    </header>
  );
}

export function Lead({ kicker, tone = "ok", children }: { kicker: string; tone?: "ok" | "alert" | "seat"; children: ReactNode }) {
  return (
    <section className={`lead ${tone}`} data-shell aria-live="polite" aria-label={kicker}>
      <p>{children}</p>
    </section>
  );
}

export interface FigSpec {
  label: string;
  value: number;
  format?: (n: number) => string;
  unit?: string;
  note?: ReactNode;
  tone?: "cut" | "ok" | "seat";
  delta?: { text: string; dir: "up" | "down" | "flat" };
}

export function Figures({ figs }: { figs: FigSpec[] }) {
  return (
    <section className="figs" style={{ ["--cols" as string]: figs.length }} data-shell aria-label="Key figures">
      {figs.map(f => (
        <div key={f.label} className={`fig ${f.tone || ""}`} data-item>
          <div className="fig-label">{f.label}</div>
          <div className="fig-value">
            <Num value={f.value} format={f.format} />
            {f.unit && <small>{f.unit}</small>}
            {f.delta && <span className={`delta ${f.delta.dir}`}>{f.delta.text}</span>}
          </div>
          {f.note && <div className="fig-note">{f.note}</div>}
        </div>
      ))}
    </section>
  );
}

export function FiguresSkeleton({ n = 5 }: { n?: number }) {
  return (
    <section className="figs" style={{ ["--cols" as string]: n }} aria-busy="true">
      {Array.from({ length: n }, (_, i) => (
        <div key={i} className="fig"><div className="skel" style={{ height: 13, width: "60%" }} /><div className="skel" style={{ height: 26, width: "40%", marginTop: 6 }} /></div>
      ))}
    </section>
  );
}

export function Panel({ title, sub, tools, children, flush, className }: { title?: string; sub?: string; tools?: ReactNode; children: ReactNode; flush?: boolean; className?: string }) {
  return (
    <section className={`panel ${className || ""}`} data-shell>
      {title && (
        <div className="panel-head">
          <div data-head>
            <h2>{title}</h2>
            {sub && <p>{sub}</p>}
          </div>
          {tools}
        </div>
      )}
      {flush ? children : <div className="panel-body">{children}</div>}
    </section>
  );
}

export function SectionHead({ title, sub }: { title: string; sub?: string }) {
  return (
    <div className="section-h" data-head>
      <h2>{title}</h2>
      {sub && <p>{sub}</p>}
    </div>
  );
}

export function Seg<T extends string>({ value, options, onChange, label }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(o => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>{o.label}</button>
      ))}
    </div>
  );
}

export function ErrorBox({ error }: { error: ApiError }) {
  if (error.status === 409 && error.missing.length) {
    return (
      <div className="warn" role="status">
        <b>This scenario is not complete yet.</b>
        <span>Missing input files, and who provides them:</span>
        <ul>{error.missing.map(m => <li key={m.file}><code>{m.file}</code>: {m.owner}</li>)}</ul>
        <span>Pick Toy town in the sidebar to try the workflow meanwhile.</span>
      </div>
    );
  }
  return (
    <div className="err" role="alert">
      <b>Could not load this scenario.</b>
      <span>{error.message}</span>
    </div>
  );
}

export const Icon = {
  check: <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7" /></svg>,
  cross: <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="m4.5 4.5 7 7m0-7-7 7" /></svg>,
  play: <svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M5 3.2v9.6c0 .5.5.8.9.5l7.2-4.8a.6.6 0 0 0 0-1L5.9 2.7c-.4-.3-.9 0-.9.5Z" /></svg>,
  download: <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M8 2.5v8m-3.5-3L8 11l3.5-3.5M3 13.5h10" /></svg>,
  arrow: <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 8h10m-4-4 4 4-4 4" /></svg>,
};

/* ---------- the block repeat ---------- */

const repeatCols = (n: number) => (n <= 4 ? n : n <= 9 ? 3 : n <= 16 ? 4 : 5);

/** Screen 1: one block per pickup point, printed in the flood status colour. */
export function ImpactRepeat({ pickups, hot, onHot }: { pickups: PickupPoint[]; hot: string | null; onHot: (id: string | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const cols = repeatCols(pickups.length);
  const sig = pickups.map(p => p.id + p.status).join();
  useEffect(() => { if (ref.current) stamp(ref.current.children, cols, 120); }, [sig, cols]);
  const sorted = [...pickups].sort((a, b) => rank(a.status) - rank(b.status) || b.people - a.people);
  return (
    <div ref={ref} className="repeat" style={{ ["--cols" as string]: cols }} role="list" aria-label="Pickup points by flood status">
      {sorted.map(p => (
        <button
          key={p.id} type="button" role="listitem"
          className={`block ${p.status} ${hot === p.id ? "hot" : ""}`}
          onMouseEnter={() => onHot(p.id)} onMouseLeave={() => onHot(null)}
          onFocus={() => onHot(p.id)} onBlur={() => onHot(null)}
          aria-label={`${p.id}: ${p.people} people, ${STATUS_TEXT[p.status]}`}
        >
          <span className="b-id">{p.id}</span>
          <span className="b-n">{fmt(p.people)}</span>
          <span className="b-s">{SHORT[p.status]}</span>
        </button>
      ))}
    </div>
  );
}

const SHORT: Record<Status, string> = { reachable: "Reachable", cut_off: "Cut off", never: "Never reachable" };
const rank = (s: Status) => (s === "cut_off" ? 0 : s === "never" ? 1 : 2);

/** Screen 2: each block fills from the bottom with the share of its people the vehicles bring to a hospital. */
export function AllocationRepeat({ rows, mode, hot, onHot }: { rows: PickupRow[]; mode: "flood" | "baseline"; hot: string | null; onHot: (id: string | null) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  const cols = repeatCols(rows.length);
  useEffect(() => { if (ref.current) stamp(ref.current.children, cols, 80); }, [rows.length, cols]);
  const sorted = [...rows].sort((a, b) => b.demand_count - a.demand_count);
  return (
    <div ref={ref} className="repeat" style={{ ["--cols" as string]: cols }} role="list" aria-label="People served by pickup point">
      {sorted.map(r => {
        const served = mode === "flood" ? r.flood_served : r.baseline_served;
        const share = r.demand_count ? served / r.demand_count : 1;
        const full = served >= r.demand_count;
        const reason: Reason | "" = mode === "flood" ? r.flood_reason : (served < r.demand_count ? "capacity_exhausted" : "");
        const left = r.demand_count - served;
        return (
          <button
            key={r.pickup_id} type="button" role="listitem"
            className={`block alloc ${full ? "full" : ""} ${share >= 0.3 ? "lo" : ""} ${reason} ${hot === r.pickup_id ? "hot" : ""}`}
            style={{ ["--served" as string]: share.toFixed(3) }}
            onMouseEnter={() => onHot(r.pickup_id)} onMouseLeave={() => onHot(null)}
            onFocus={() => onHot(r.pickup_id)} onBlur={() => onHot(null)}
            aria-label={`${r.pickup_id}: ${served} of ${r.demand_count} people served`}
          >
            <span className="fill" aria-hidden="true" />
            <span className="b-id">{r.pickup_id}</span>
            <span className="b-n">{fmt(served)}<small>/ {fmt(r.demand_count)}</small></span>
            <span className="b-s">{full ? "All served" : reason === "no_route" ? "No hospital reachable" : `${fmt(left)} left`}</span>
          </button>
        );
      })}
    </div>
  );
}
