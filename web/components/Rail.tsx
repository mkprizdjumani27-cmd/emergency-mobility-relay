"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { STATIC, useScenarios } from "@/lib/api";
import { useScenario } from "./scenario";

const NAV = [
  { href: "/", n: "00", label: "Briefing" },
  { href: "/impact", n: "01", label: "Flood impact & map" },
  { href: "/allocation", n: "02", label: "Vehicle allocation" },
];

const FALLBACK = [
  { id: "hyderabad", name: "Hyderabad, Sindh", ready: true, blurb: "", missing: [], folder: "" },
  { id: "toy", name: "Toy town", ready: true, blurb: "", missing: [], folder: "" },
];

export function Mark({ className }: { className?: string }) {
  // a pickup (square) relayed along a route to a hospital (ring)
  return (
    <svg className={className} viewBox="0 0 34 34" aria-hidden="true">
      <rect width="34" height="34" rx="6" fill="#303c85" />
      <path d="M10 23 C 10 13, 24 21, 24 11" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" />
      <rect x="6.5" y="19.5" width="7" height="7" rx="1.5" fill="#fff" />
      <circle cx="24" cy="11" r="3.6" fill="#303c85" stroke="#fff" strokeWidth="2.6" />
    </svg>
  );
}

export function Rail() {
  const path = usePathname();
  const { id, setId } = useScenario();
  const { data: scenarios } = useScenarios();

  return (
    <aside className="rail">
      <Link href={`/?s=${id}`} className="brand" aria-label="Emergency Mobility Relay, briefing">
        <Mark className="brand-mark" />
        <span>
          <div className="brand-name">Emergency Mobility Relay</div>
          <div className="brand-sub">Flood planning demonstrator</div>
        </span>
      </Link>

      <nav aria-label="Screens">
        <div className="rail-label">Screens</div>
        <div className="nav">
          {NAV.map(item => (
            <Link key={item.href} href={`${item.href}?s=${id}`} aria-current={path === item.href ? "page" : undefined}>
              <span className="n">{item.n}</span>
              <span>{item.label}</span>
            </Link>
          ))}
        </div>
      </nav>

      <div>
        <div className="rail-label" id="scen-label">Scenario</div>
        <div className="scen" role="group" aria-labelledby="scen-label">
          {(scenarios || FALLBACK).map(s => (
            <button key={s.id} type="button" className="scen-opt" aria-pressed={s.id === id} onClick={() => setId(s.id)}>
              <b>{s.name}</b>
              <span>{s.ready ? (s.id === "toy" ? "Synthetic test network" : "OSM roads, simulated fleet") : `${s.missing.length} input file(s) missing`}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="rail-foot">
        <b>Planning demonstrator.</b> Not an emergency dispatch system. Routes avoid roads marked closed in the model and need authority verification.
        {STATIC && <> <b>Online demo:</b> results were precomputed with the same optimiser; run the repository locally to compute them live.</>}
      </div>
    </aside>
  );
}
