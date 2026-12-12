"use client";

import Link from "next/link";
import { useState } from "react";
import { MapView } from "@/components/MapView";
import { useScenario } from "@/components/scenario";
import { ErrorBox, Figures, FiguresSkeleton, Icon, ImpactRepeat, Lead, Masthead, Panel, useChoreo } from "@/components/ui";
import { fmt, labelList, plural, useAllocation, useImpact, useNetwork, type Comparison, type Impact } from "@/lib/api";

export default function Briefing() {
  const { id } = useScenario();
  const { data: impact, error } = useImpact(id);
  const { data: network } = useNetwork(impact ? id : null);
  const { result } = useAllocation(id);
  const [hot, setHot] = useState<string | null>(null);
  const ref = useChoreo(!!impact, id);

  return (
    <div className="page" ref={ref}>
      <Masthead
        tag="Briefing"
        meta={[impact?.dataset.name || "Loading scenario", "Planning scenario, not live data", "Simulated demand and fleet"]}
        title="Who loses hospital access when roads flood?"
        sub="And how many people can local vehicles still bring to a hospital? Emergency Mobility Relay removes roads marked closed from the real OpenStreetMap network, checks which pickup points can still reach a hospital, and allocates the available local vehicles to direct trips."
      />

      {error && <ErrorBox error={error} />}
      {!impact && !error && <FiguresSkeleton />}

      {impact && (
        <>
          <Lead kicker={`Situation · ${impact.dataset.name}`} tone={impact.totals.pickups_cut_off ? "alert" : result?.stats.flood.unserved ? "seat" : "ok"}>
            <Summary impact={impact} result={result} />
          </Lead>

          <Figures figs={[
            { label: "Pickup points", value: impact.totals.pickups, note: `${fmt(impact.totals.pickups_cut_off)} cut off by closures`, tone: impact.totals.pickups_cut_off ? "cut" : undefined },
            { label: "People waiting", value: impact.totals.people, note: `${fmt(impact.totals.vulnerable)} vulnerable` },
            { label: "Hospitals in the network", value: impact.totals.hospitals, note: labelList(impact.labels.hospitals) },
            { label: "Roads marked closed", value: impact.totals.closed_roads, note: labelList(impact.labels.closed_roads) },
            { label: "Local vehicles", value: impact.totals.vehicles, note: `${fmt(impact.totals.seats)} seats, one trip each` },
          ]} />

          <div className="split-map">
            <MapView
              impact={impact} network={network} hot={hot} onHot={setHot}
              routes={result ? result.flood.routes : []}
              label={`Map of ${impact.dataset.name}: road network, hospitals, pickup points and roads marked closed`}
            />
            <Panel title="Pickup points" sub="People waiting at each pickup, coloured by hospital access in the flood scenario.">
              <div className="stack">
                <ImpactRepeat pickups={impact.pickups} hot={hot} onHot={setHot} />
                <div className="key">
                  <span><i className="k-ok" />Hospital reachable</span>
                  <span><i className="k-cut" />Cut off</span>
                  <span><i className="k-never" />Never reachable</span>
                </div>
                <div className="key">
                  <span><i className="line net" />Modelled roads</span>
                  <span><i className="line closed" />Marked closed</span>
                  <span><i className="hosp" />Hospital</span>
                  {result && <span><i className="line" />Vehicle route</span>}
                </div>
              </div>
            </Panel>
          </div>
        </>
      )}

      <section className="steps" data-shell aria-label="How it works">
        <Link className="step" href={`/impact?s=${id}`} data-item>
          <Pic kind="impact" />
          <h3><b>1</b>Remove the roads marked closed</h3>
          <p>Each pickup point is checked for a reachable hospital before and after the closures.</p>
          <span className="step-go">Open the map →</span>
        </Link>
        <Link className="step" href={`/allocation?s=${id}`} data-item>
          <Pic kind="alloc" />
          <h3><b>2</b>One direct trip per vehicle</h3>
          <p>An optimiser serves the most people first, then priority, then travel time, within seat capacity.</p>
          <span className="step-go">Run the allocation →</span>
        </Link>
        <Link className="step" href={`/allocation?s=${id}#results`} data-item>
          <Pic kind="results" />
          <h3><b>3</b>A reason for every person left</h3>
          <p>Baseline against flood, vulnerable people served, and unserved demand with its reason.</p>
          <span className="step-go">See the results →</span>
        </Link>
      </section>

      <Panel title="Scope of this demonstrator" sub="What the results mean, and what they do not." flush>
        <div className="scope">
          <div>
            <h3>It does</h3>
            <ul>
              <li><span style={{ color: "var(--accent)" }}>{Icon.check}</span>Show pickup points that lose hospital access</li>
              <li><span style={{ color: "var(--accent)" }}>{Icon.check}</span>Compute direct, single-leg trips that avoid roads marked closed</li>
              <li><span style={{ color: "var(--accent)" }}>{Icon.check}</span>Report unserved demand and why it is unserved</li>
            </ul>
          </div>
          <div>
            <h3>It does not</h3>
            <ul>
              <li><span style={{ color: "var(--cut)" }}>{Icon.cross}</span>Detect floods automatically or track vehicles live</li>
              <li><span style={{ color: "var(--cut)" }}>{Icon.cross}</span>Guarantee that a road not marked closed is safe</li>
              <li><span style={{ color: "var(--cut)" }}>{Icon.cross}</span>Dispatch vehicles: routes need authority verification</li>
            </ul>
          </div>
        </div>
      </Panel>

      <footer className="foot">
        <span>Every input is labelled source-derived, manually entered or simulated. Simulated demand and fleet are not real-world measurements.</span>
        <span>Map data © OpenStreetMap contributors (ODbL)</span>
      </footer>
    </div>
  );
}

function Summary({ impact, result }: { impact: Impact; result: Comparison | null }) {
  const t = impact.totals;
  const closed = plural(t.closed_roads, "road");
  return (
    <>
      {t.pickups_cut_off
        ? <>The {closed} marked closed <em>cut {fmt(t.pickups_cut_off)} of {fmt(t.pickups)} pickup points off from every hospital</em>, leaving {fmt(t.people_cut_off)} people with no route. </>
        : <>No pickup point is cut off from every hospital by the {closed} marked closed. </>}
      {result
        ? <>Local vehicles bring <strong>{fmt(result.stats.flood.served)} of {fmt(result.stats.flood.total_demand)} people ({result.stats.flood.served_pct.toFixed(0)}%)</strong> to a reachable hospital; {topReason(result)}</>
        : <>{fmt(t.people)} people wait at {fmt(t.pickups)} pickup points, and {fmt(t.vehicles)} local vehicles offer {fmt(t.seats)} seats for one trip each.</>}
    </>
  );
}

function topReason(r: Comparison) {
  const by = r.stats.flood.unserved_by_reason;
  const left = r.stats.flood.unserved;
  if (!left) return "nobody is left behind.";
  const [reason] = (Object.entries(by) as [keyof typeof by, number][]).sort((a, b) => b[1] - a[1])[0];
  const why = { capacity_exhausted: "the vehicles run out of seats", insufficient_fleet: "no vehicle is left for them", no_route: "no hospital is reachable" }[reason];
  return <>{fmt(left)} people are left because <em className={reason === "no_route" ? undefined : "seat"}>{why}</em>.</>;
}

function Pic({ kind }: { kind: "impact" | "alloc" | "results" }) {
  if (kind === "impact") return (
    <svg className="pic" viewBox="0 0 240 74" aria-hidden="true">
      <path d="M6 58 60 40 112 46 170 20 234 28" fill="none" stroke="#c7cce6" strokeWidth="2" />
      <path d="M40 8 60 40 76 70M112 46 132 70M170 20 186 4" fill="none" stroke="#c7cce6" strokeWidth="1.5" />
      <path d="M112 46 170 20" fill="none" stroke="#a6302b" strokeWidth="4" strokeDasharray="5 4" />
      <rect x="54" y="34" width="12" height="12" rx="2" fill="#f0f1f8" stroke="#303c85" strokeWidth="1.5" />
      <rect x="126" y="62" width="12" height="12" rx="2" fill="#a6302b" />
      <circle cx="228" cy="28" r="5" fill="#fff" stroke="#141729" strokeWidth="2" />
    </svg>
  );
  if (kind === "alloc") return (
    <svg className="pic" viewBox="0 0 240 74" aria-hidden="true">
      {[0, 1, 2].map(i => <rect key={i} x={10 + i * 22} y={22} width="18" height="18" rx="2" fill={i === 2 ? "#f7eedb" : "#303c85"} stroke={i === 2 ? "#ecd7aa" : "none"} />)}
      <path d="M80 31 C 120 31, 140 12, 196 14" fill="none" stroke="#303c85" strokeWidth="3" strokeLinecap="round" />
      <path d="M80 31 C 120 33, 150 56, 196 56" fill="none" stroke="#303c85" strokeWidth="3" strokeLinecap="round" opacity=".55" />
      <circle cx="206" cy="14" r="6" fill="#fff" stroke="#141729" strokeWidth="2" />
      <circle cx="206" cy="56" r="6" fill="#fff" stroke="#141729" strokeWidth="2" />
    </svg>
  );
  return (
    <svg className="pic" viewBox="0 0 240 74" aria-hidden="true">
      <line x1="6" y1="70" x2="234" y2="70" stroke="#e0e2ec" />
      {[52, 60, 38, 66, 44, 58].map((h, i) => (
        <g key={i}>
          <rect x={14 + i * 37} y={70 - h} width="14" height={h} rx="1.5" fill="#303c85" />
          <rect x={14 + i * 37} y={70 - h - (i % 3 === 1 ? 0 : 10)} width="14" height={i % 3 === 1 ? 0 : 10} rx="1.5" fill="#c08a2a" />
        </g>
      ))}
    </svg>
  );
}
