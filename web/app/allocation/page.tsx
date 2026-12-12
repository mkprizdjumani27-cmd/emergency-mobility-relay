"use client";

import { useState } from "react";
import { Bars } from "@/components/Chart";
import { MapView } from "@/components/MapView";
import { useScenario } from "@/components/scenario";
import { AllocationRepeat, ErrorBox, Figures, FiguresSkeleton, Icon, Lead, Masthead, Panel, SectionHead, Seg, useChoreo } from "@/components/ui";
import {
  LABEL_TEXT, STATIC, fileUrl, fmt, labelList, plural, useAllocation, useImpact, useNetwork,
  type Comparison, type Impact, type Reason,
} from "@/lib/api";

type Mode = "flood" | "baseline";
const REASONS: { key: Reason; label: string; cls: string }[] = [
  { key: "no_route", label: "No hospital reachable", cls: "b-cut" },
  { key: "insufficient_fleet", label: "No vehicle left", cls: "b-fleet" },
  { key: "capacity_exhausted", label: "Not enough seats", cls: "b-seat" },
];

export default function AllocationScreen() {
  const { id } = useScenario();
  const { data: impact, error } = useImpact(id);
  const alloc = useAllocation(id);
  const ref = useChoreo(!!impact, id + (alloc.result ? "r" : ""));
  const running = alloc.state?.status === "running";

  return (
    <div className="page" ref={ref}>
      <Masthead
        tag="Screen 02"
        meta={[impact?.dataset.name || "Loading scenario", "Baseline against flood"]}
        title="Vehicle allocation and results"
        sub="Allocate the available local vehicles to direct pickup-to-hospital trips, then compare the baseline with the flood scenario."
      />

      {error && <ErrorBox error={error} />}
      {!impact && !error && <FiguresSkeleton n={4} />}

      {impact && <Inputs impact={impact} />}

      {impact && !alloc.result && (
        <Panel flush>
          {running ? (
            <div className="run" aria-live="polite">
              <button type="button" className="btn primary busy" disabled>{Icon.play}Optimising</button>
              <div className="progress">
                <div className="phases">
                  {phases(alloc.state?.elapsed_s || 0, id).map(p => <span key={p.label} className={p.state}>{p.label}</span>)}
                  <span style={{ background: "none", marginLeft: "auto" }}>{Math.round(alloc.state?.elapsed_s || 0)} s</span>
                </div>
                <div className="track"><i /></div>
              </div>
            </div>
          ) : (
            <div className="empty">
              <h3>No allocation results yet</h3>
              <p>
                Running the allocation solves three plans with the same {fmt(impact.totals.vehicles)} vehicles and {fmt(impact.totals.people)} people:
                the baseline with no closures, the flood scenario, and the flood scenario without priority weights.
                {STATIC ? " This online demo replays results precomputed with the same optimiser." : id === "hyderabad" ? " On the real network this takes 10 to 40 seconds." : ""}
              </p>
              <button type="button" className="btn primary" onClick={alloc.run}>{Icon.play}Run allocation</button>
              {alloc.state?.status === "error" && <div className="err" role="alert"><b>The allocation failed.</b><span>{alloc.state.error}</span></div>}
              {alloc.error && <ErrorBox error={alloc.error} />}
            </div>
          )}
        </Panel>
      )}

      {impact && alloc.result && <Results id={id} impact={impact} r={alloc.result} elapsed={alloc.state?.elapsed_s || 0} />}
    </div>
  );
}

function phases(t: number, id: string) {
  const span = STATIC ? 0.8 : id === "hyderabad" ? 4 : 0.6;
  return ["Baseline", "Flood scenario", "Flood without priority"].map((label, i) => ({
    label, state: t > (i + 1) * span ? "done" : t >= i * span ? "on" : "",
  }));
}

function Inputs({ impact }: { impact: Impact }) {
  return (
    <section className="panel" data-shell>
      <details className="fold" style={{ borderTop: 0 }}>
        <summary>Input data: {plural(impact.totals.vehicles, "vehicle")} with {fmt(impact.totals.seats)} seats, {fmt(impact.totals.people)} people at {plural(impact.totals.pickups, "pickup point")}</summary>
        <div className="fold-body split">
          <div className="tbl-wrap">
            <table className="tbl">
              <thead><tr><th>Vehicle</th><th>Type</th><th className="num">Capacity</th><th className="num">Speed (km/h)</th><th>Data</th></tr></thead>
              <tbody>{impact.vehicles.map(v => (
                <tr key={v.id}><td className="mono">{v.id}</td><td>{v.type}</td><td className="num">{v.capacity}</td><td className="num">{v.speed_kmh}</td><td>{LABEL_TEXT[v.label]}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead><tr><th>Pickup</th><th className="num">People</th><th className="num">Vulnerable</th><th className="num">Priority weight</th><th>Data</th></tr></thead>
              <tbody>{impact.pickups.map(p => (
                <tr key={p.id}><td className="mono">{p.id}</td><td className="num">{p.people}</td><td className="num">{p.vulnerable}</td><td className="num">{p.priority}</td><td>{LABEL_TEXT[impact.labels.demand[0]] || "Simulated"}</td></tr>
              ))}</tbody>
            </table>
          </div>
        </div>
      </details>
    </section>
  );
}

function Results({ id, impact, r, elapsed }: { id: string; impact: Impact; r: Comparison; elapsed: number }) {
  const { data: network } = useNetwork(id);
  const [hot, setHot] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>("flood");
  const { baseline, flood, flood_plain: plain, flood_vs_baseline: change } = r.stats;
  const servedChange = flood.served - baseline.served;
  const vulnerableLeft = flood.vulnerable_total - flood.vulnerable_served;
  const reasons = r.stats[mode].unserved_by_reason;
  const unserved = r[mode].unserved;
  const simulated = Object.values(r.stats.input_labels).some(v => v.includes("simulated"));
  const cutCause = flood.unserved_by_reason.no_route > 0 || change.people_cut_off > 0;
  const em = cutCause ? undefined : "seat";

  return (
    <div className="page" id="results" style={{ gap: 26 }}>
      <Lead kicker="Key result · flood scenario" tone={cutCause ? "alert" : flood.unserved ? "seat" : "ok"}>
        {change.people_cut_off > 0 && <><em>{fmt(change.people_cut_off)} people at {plural(change.newly_no_route.length, "pickup point")} lose access to every hospital</em> when the roads are marked closed. </>}
        The available vehicles bring <strong>{fmt(flood.served)} of {fmt(flood.total_demand)} people ({flood.served_pct.toFixed(0)}%)</strong> to a reachable hospital
        {servedChange < 0 ? <>, <em>{fmt(-servedChange)} fewer</em> than without closures.</> : servedChange === 0 ? ", as many as without closures." : <>, {fmt(servedChange)} more than without closures.</>}
        {vulnerableLeft > 0 ? <> <em className={em}>{fmt(vulnerableLeft)} vulnerable people</em> remain unserved.</> : flood.vulnerable_total ? <> All {fmt(flood.vulnerable_total)} vulnerable people are served.</> : null}
      </Lead>

      <Figures figs={[
        { label: "Total Demand (people)", value: flood.total_demand },
        { label: "People Served", value: flood.served, tone: "ok", delta: { text: `${servedChange >= 0 ? "+" : "−"}${fmt(Math.abs(servedChange))} vs baseline`, dir: servedChange < 0 ? "down" : servedChange > 0 ? "up" : "flat" } },
        { label: "People Unserved", value: flood.unserved, tone: cutCause ? "cut" : flood.unserved ? "seat" : undefined },
        { label: "Share of Demand Served", value: flood.served_pct, format: n => `${n.toFixed(1)}%` },
      ]} />

      <section className="panel" data-shell>
        <div className="panel-body stack" style={{ gap: 10 }}>
          <div className="bar" role="img" aria-label={`${flood.served} served, ${flood.unserved} unserved of ${flood.total_demand}`}>
            <span className="b-served" style={{ flexGrow: flood.served }} />
            {REASONS.map(x => <span key={x.key} className={x.cls} style={{ flexGrow: flood.unserved_by_reason[x.key] || 0 }} />)}
          </div>
          <div className="key">
            <span><i className="k-served" />Served · {fmt(flood.served)}</span>
            {REASONS.map(x => flood.unserved_by_reason[x.key] ? <span key={x.key}><i className={x.key === "no_route" ? "k-cut" : "k-seat"} />{x.label} · {fmt(flood.unserved_by_reason[x.key])}</span> : null)}
            <span style={{ marginLeft: "auto" }}>{plural(flood.vehicles_used, "vehicle")} used of {fmt(flood.vehicles_available)} · {flood.total_route_km} km of routes · {flood.mean_trip_min} min mean trip</span>
          </div>
          {!(flood.optimal && baseline.optimal) && <p className="note">The optimiser stopped at its time limit on at least one run, so the plan shown is the best found, not proven optimal.</p>}
          <p className="note">{STATIC ? "Precomputed" : "Computed"} in {elapsed < 1 ? "under a second" : `${elapsed.toFixed(0)} s`}: three optimiser runs on the same vehicles and demand.</p>
        </div>
      </section>

      <div className="split">
        <Panel title="People served by pickup point" sub="Each block fills with the share of its people brought to a hospital." tools={
          <Seg<Mode> label="Scenario" value={mode} onChange={setMode} options={[{ value: "flood", label: "Flood" }, { value: "baseline", label: "Baseline" }]} />
        }>
          <div className="stack">
            <AllocationRepeat rows={r.pickups} mode={mode} hot={hot} onHot={setHot} />
            <div className="key">
              <span><i className="k-served" />Served</span>
              <span><i className="k-seat" />Waiting: not enough seats or vehicles</span>
              <span><i className="k-cut" />No hospital reachable</span>
            </div>
          </div>
        </Panel>

        <Panel title="Unserved demand" sub={`Who cannot be served in the ${mode} scenario, and why.`} flush>
          <div className="figs" style={{ ["--cols" as string]: 3, border: 0, borderBottom: "1px solid var(--border)", borderRadius: 0 }}>
            {REASONS.map(x => (
              <div key={x.key} className={`fig ${x.key === "no_route" && reasons[x.key] ? "cut" : ""}`}>
                <div className="fig-label">{x.label}</div>
                <div className="fig-value">{fmt(reasons[x.key] || 0)}<small>people</small></div>
              </div>
            ))}
          </div>
          {unserved.length ? (
            <div className="tbl-wrap">
              <table className="tbl">
                <thead><tr><th>Pickup</th><th className="num">People unserved</th><th>Reason</th><th className="hide-sm">Data</th></tr></thead>
                <tbody>{unserved.map(u => (
                  <tr key={u.pickup_id} className={hot === u.pickup_id ? "hot" : undefined} onMouseEnter={() => setHot(u.pickup_id)} onMouseLeave={() => setHot(null)}>
                    <td className="mono">{u.pickup_id}</td>
                    <td className="num">{fmt(u.unserved_count)}</td>
                    <td><span className={`badge ${u.reason}`}>{u.reason_text}</span></td>
                    <td className="hide-sm">{LABEL_TEXT[u.data_label]}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          ) : <div className="empty"><p>All demand is served in this scenario.</p></div>}
        </Panel>
      </div>

      <SectionHead title="Vehicle assignments, flood scenario" sub="One direct trip per vehicle: start, pickup, hospital. Routes avoid roads marked closed in the model." />
      <div className="stack" style={{ gap: 14 }}>
        <div data-shell style={{ minWidth: 0 }}>
          <MapView impact={impact} network={network} routes={r.flood.routes} hot={hot} onHot={setHot} height={520} label="Flood scenario routes" />
        </div>
        <section className="panel" data-shell style={{ maxHeight: 440, overflow: "auto", overscrollBehavior: "contain" }}>
          <table className="tbl">
            <thead style={{ position: "sticky", top: 0 }}><tr><th>Vehicle</th><th>Pickup</th><th>Hospital</th><th className="num">Passengers</th><th className="num">Capacity</th><th className="num">Travel Time (min)</th></tr></thead>
            <tbody>{r.flood.assignments.map(a => (
              <tr key={a.vehicle_id} className={hot === a.pickup_id ? "hot" : undefined} onMouseEnter={() => setHot(a.pickup_id)} onMouseLeave={() => setHot(null)}>
                <td className="mono">{a.vehicle_id}</td><td className="mono">{a.pickup_id}</td><td className="mono" title={a.hospital_id}>{a.hospital_id.replace("hosp_node_", "H-")}</td>
                <td className="num">{a.passengers}</td><td className="num">{a.capacity}</td><td className="num">{a.est_travel_min.toFixed(1)}</td>
              </tr>
            ))}</tbody>
          </table>
        </section>
      </div>
      <p className="note">Routes avoid roads marked closed in the model; their real-world safety has not been verified. Map data © OpenStreetMap contributors (ODbL).</p>

      <Panel title="Automatic checks" sub="Verified on every run, for both scenarios." flush>
        <div className="checks">
          {r.checks.map(c => (
            <div key={c.label} className={`check ${c.ok ? "" : "fail"}`} data-item>
              <span className="ic">{c.ok ? Icon.check : Icon.cross}</span>
              <b>{c.label}</b>
              <span>{c.detail}</span>
            </div>
          ))}
        </div>
      </Panel>

      <SectionHead title="Baseline against flood" sub="Same vehicles and demand, with and without the roads marked closed." />
      <Figures figs={[
        { label: "Baseline Served", value: baseline.served },
        { label: "Flood Served", value: flood.served, tone: "ok", delta: { text: `${servedChange >= 0 ? "+" : "−"}${fmt(Math.abs(servedChange))}`, dir: servedChange < 0 ? "down" : servedChange > 0 ? "up" : "flat" } },
        { label: "People at Pickups Cut Off", value: change.people_cut_off, tone: change.people_cut_off ? "cut" : undefined, note: "Had a hospital in the baseline, none after the closures" },
      ]} />
      <div className="split">
        <Panel title="People served and unserved">
          <Bars label="People served and unserved, baseline and flood" series={[
            { key: "served", label: "Served", color: "#303c85" },
            { key: "unserved", label: "Unserved", color: "#c08a2a" },
          ]} groups={[
            { label: "Baseline", values: { served: baseline.served, unserved: baseline.unserved } },
            { label: "Flood", values: { served: flood.served, unserved: flood.unserved } },
          ]} />
        </Panel>
        <Panel title="Vehicles used">
          <Bars label="Vehicles used, baseline and flood" series={[
            { key: "used", label: "Vehicles used", color: "#303c85" },
            { key: "idle", label: "Vehicles idle", color: "#c7cce6" },
          ]} groups={[
            { label: "Baseline", values: { used: baseline.vehicles_used, idle: baseline.vehicles_available - baseline.vehicles_used } },
            { label: "Flood", values: { used: flood.vehicles_used, idle: flood.vehicles_available - flood.vehicles_used } },
          ]} />
        </Panel>
      </div>

      <SectionHead title="Vulnerable people" sub="Elderly, injured or otherwise vulnerable passengers." />
      <Figures figs={[
        { label: "Total Vulnerable", value: flood.vulnerable_total },
        { label: "Vulnerable Served (flood)", value: flood.vulnerable_served, tone: "ok" },
        { label: "Vulnerable Unserved (flood)", value: Math.max(vulnerableLeft, 0), tone: vulnerableLeft > 0 ? (cutCause ? "cut" : "seat") : undefined },
      ]} />
      <section className="panel" data-shell>
        <div className="panel-body stack" style={{ gap: 8 }}>
          <div className="bar"><span className="b-served" style={{ flexGrow: flood.vulnerable_served }} /><span className={cutCause ? "b-cut" : "b-seat"} style={{ flexGrow: Math.max(vulnerableLeft, 0) }} /></div>
          <p className="note">{flood.vulnerable_total ? `${((flood.vulnerable_served / flood.vulnerable_total) * 100).toFixed(1)}%` : "0%"} of vulnerable people served in the flood scenario. Upper bound: vulnerable passengers are assumed to board first.</p>
        </div>
      </section>

      <section className="panel" data-shell>
        <details className="fold" style={{ borderTop: 0 }}>
          <summary>Effect of prioritisation: priority weights and vulnerable bonus against a plain head count</summary>
          <div className="fold-body stack">
            <div className="figs" style={{ ["--cols" as string]: 2 }}>
              <div className="fig"><div className="fig-label">People served</div><div className="fig-value">{fmt(flood.served)}<span className="delta">{signed(flood.served - plain.served)} vs plain head count</span></div></div>
              <div className="fig"><div className="fig-label">Vulnerable served</div><div className="fig-value">{fmt(flood.vulnerable_served)}<span className="delta">{signed(flood.vulnerable_served - plain.vulnerable_served)} vs plain head count</span></div></div>
            </div>
            <p className="note">
              {r.stats.priority_tradeoff.gaining.length ? <>Prioritising moves seats toward <b>{r.stats.priority_tradeoff.gaining.join(", ")}</b></> : "Prioritising moves no seats"}
              {r.stats.priority_tradeoff.losing.length ? <>, away from <b>{r.stats.priority_tradeoff.losing.join(", ")}</b>.</> : "."}
            </p>
          </div>
        </details>
        <details className="fold">
          <summary>Details by pickup point</summary>
          <div className="fold-body stack">
            <div className="tbl-wrap">
              <table className="tbl">
                <thead><tr><th>Pickup</th><th className="num">Demand</th><th className="num">Served (baseline)</th><th className="num">Served (flood)</th><th className="num">Unserved (flood)</th><th>Flood status</th><th>Data</th></tr></thead>
                <tbody>{r.pickups.map(p => (
                  <tr key={p.pickup_id}>
                    <td className="mono">{p.pickup_id}</td><td className="num">{p.demand_count}</td>
                    <td className="num">{p.baseline_served !== p.flood_served ? <s>{p.baseline_served}</s> : p.baseline_served}</td>
                    <td className="num">{p.flood_served}</td><td className="num">{p.demand_count - p.flood_served}</td>
                    <td>{p.flood_reason ? <span className={`badge ${p.flood_reason}`}>{r.reason_text[p.flood_reason]}</span> : <span className="badge ok">Fully served</span>}</td>
                    <td>{LABEL_TEXT[p.data_label]}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <Bars label="People served by pickup point, baseline and flood" series={[
              { key: "b", label: "Baseline", color: "#8790c6" },
              { key: "f", label: "Flood", color: "#303c85" },
            ]} groups={r.pickups.map(p => ({ label: p.pickup_id, values: { b: p.baseline_served, f: p.flood_served } }))} />
          </div>
        </details>
      </section>

      <Panel title="Download results" sub="The same files as the command-line module (docs/SCHEMAS.md).">
        <div className="downloads">
          <a className="btn" href={fileUrl(id, "all.zip")} download={`results_${id}.zip`}>{Icon.download}All results (zip)</a>
          <a className="btn" href={fileUrl(id, "flood/assignments.csv")} download={`assignments_flood_${id}.csv`}>{Icon.download}Assignments (flood, CSV)</a>
          <a className="btn" href={fileUrl(id, "flood/unserved.csv")} download={`unserved_flood_${id}.csv`}>{Icon.download}Unserved demand (flood, CSV)</a>
          <a className="btn" href={fileUrl(id, "comparison.md")} download={`comparison_${id}.md`}>{Icon.download}Report section (Markdown)</a>
        </div>
      </Panel>

      <Panel title="Data sources and limitations">
        <div className="stack">
          <div className="note" style={{ display: "grid", gap: 4 }}>
            {Object.entries(r.stats.input_labels).map(([name, values]) => (
              <span key={name}><b>{name.replace("_", " ").replace(/^./, c => c.toUpperCase())}:</b> {labelList(values)}</span>
            ))}
          </div>
          {simulated && <div className="warn">Some inputs are simulated: results illustrate the method and are not real-world measurements.</div>}
          <ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6, fontSize: 14 }}>
            {r.stats.limitations.map(l => <li key={l}>{l.replace(/`/g, "")}</li>)}
          </ul>
        </div>
      </Panel>
    </div>
  );
}

const signed = (n: number) => `${n >= 0 ? "+" : "−"}${fmt(Math.abs(n))}`;
