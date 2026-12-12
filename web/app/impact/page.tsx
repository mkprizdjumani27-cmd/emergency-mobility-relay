"use client";

import { useState } from "react";
import { MapView } from "@/components/MapView";
import { useScenario } from "@/components/scenario";
import { ErrorBox, Figures, FiguresSkeleton, Icon, ImpactRepeat, Lead, Masthead, Panel, Seg, useChoreo } from "@/components/ui";
import { STATUS_TEXT, fmt, labelList, plural, useAllocation, useImpact, useNetwork, type Travel } from "@/lib/api";

type RouteMode = "flood" | "baseline" | "hide";

export default function ImpactScreen() {
  const { id } = useScenario();
  const { data: impact, error } = useImpact(id);
  const { data: network } = useNetwork(impact ? id : null);
  const alloc = useAllocation(id);
  const [hot, setHot] = useState<string | null>(null);
  const [mode, setMode] = useState<RouteMode>("flood");
  const ref = useChoreo(!!impact, id);
  const result = alloc.result;
  const running = alloc.state?.status === "running";
  const routes = result && mode !== "hide" ? result[mode].routes : [];

  return (
    <div className="page" ref={ref}>
      <Masthead
        tag="Screen 01"
        meta={[impact?.dataset.name || "Loading scenario", "Flood scenario against baseline"]}
        title="Flood impact and mobility map"
        sub="Roads marked closed, hospitals, and the pickup points that lose hospital access once those roads are removed from the network."
      />

      {error && <ErrorBox error={error} />}
      {!impact && !error && <FiguresSkeleton />}

      {impact && (
        <>
          <Lead kicker="Key result · flood impact" tone={impact.totals.pickups_cut_off ? "alert" : "ok"}>
            {impact.totals.pickups_cut_off
              ? <><em>{fmt(impact.totals.pickups_cut_off)} of {fmt(impact.totals.pickups)} pickup points ({fmt(impact.totals.people_cut_off)} people)</em> lose access to every hospital when the {plural(impact.totals.closed_roads, "road")} marked closed are removed.</>
              : <>No pickup point loses hospital access: every one of the {fmt(impact.totals.pickups)} pickup points still reaches a hospital with the {plural(impact.totals.closed_roads, "road")} marked closed removed.</>}
          </Lead>

          <Figures figs={[
            { label: "Pickup Points", value: impact.totals.pickups },
            { label: "Hospitals", value: impact.totals.hospitals },
            { label: "Roads Marked Closed", value: impact.totals.closed_roads },
            { label: "Pickups Cut Off", value: impact.totals.pickups_cut_off, tone: impact.totals.pickups_cut_off ? "cut" : undefined },
            { label: "People at Cut-off Pickups", value: impact.totals.people_cut_off, tone: impact.totals.people_cut_off ? "cut" : undefined },
          ]} />

          <div className="split-map">
            <div style={{ position: "relative", minWidth: 0 }} data-shell>
              <MapView
                impact={impact} network={network} routes={routes} hot={hot} onHot={setHot} height={600}
                label={`Flood impact map of ${impact.dataset.name}`}
              />
              <div className="map-tools">
                {result ? (
                  <Seg<RouteMode> label="Routes shown on the map" value={mode} onChange={setMode} options={[
                    { value: "flood", label: "Flood routes" },
                    { value: "baseline", label: "Baseline routes" },
                    { value: "hide", label: "Hide routes" },
                  ]} />
                ) : (
                  <button type="button" className={`btn primary ${running ? "busy" : ""}`} onClick={alloc.run} disabled={running}>
                    {Icon.play}{running ? `Calculating routes · ${Math.round(alloc.state?.elapsed_s || 0)} s` : "Calculate routes"}
                  </button>
                )}
              </div>
            </div>

            <div className="stack">
              <Panel title="Pickup points" sub="People waiting at each pickup. Cut off first, then by size.">
                <div className="stack">
                  <ImpactRepeat pickups={impact.pickups} hot={hot} onHot={setHot} />
                  <div className="key">
                    <span><i className="k-ok" />Hospital reachable</span>
                    <span><i className="k-cut" />Cut off by closures</span>
                    <span><i className="k-never" />Unreachable before flood</span>
                  </div>
                  <div className="key">
                    <span><i className="line net" />Modelled roads</span>
                    <span><i className="line closed" />Marked closed</span>
                    <span><i className="hosp" />Hospital</span>
                    <span><i className="study" />Study area</span>
                    {routes.length > 0 && <span><i className="line" />{mode === "flood" ? "Flood" : "Baseline"} routes</span>}
                  </div>
                </div>
              </Panel>
              <Panel title="Data sources">
                <div className="note" style={{ display: "grid", gap: 4 }}>
                  <span><b>Pickups:</b> {labelList(impact.labels.pickups)}</span>
                  <span><b>Hospitals:</b> {labelList(impact.labels.hospitals)}</span>
                  <span><b>Closures:</b> {labelList(impact.labels.closed_roads)}</span>
                  <span><b>Demand and fleet:</b> {labelList(impact.labels.demand)}</span>
                </div>
              </Panel>
              {alloc.error && <ErrorBox error={alloc.error} />}
              {alloc.state?.status === "error" && <div className="err" role="alert"><b>The allocation failed.</b><span>{alloc.state.error}</span></div>}
            </div>
          </div>

          <p className="note">Routes avoid roads marked closed in the model. A road not marked closed is not necessarily safe; routes require authority verification. Map data © OpenStreetMap contributors (ODbL).</p>

          <Panel title="Hospital access by pickup point" sub="Nearest reachable hospital before and after the closures." flush>
            <div className="tbl-wrap">
              <table className="tbl">
                <thead>
                  <tr><th>Pickup</th><th className="num">People</th><th>Nearest hospital, baseline</th><th>Nearest hospital, flood</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {impact.pickups.map(p => (
                    <tr key={p.id} className={hot === p.id ? "hot" : undefined} onMouseEnter={() => setHot(p.id)} onMouseLeave={() => setHot(null)} data-item>
                      <td className="mono">{p.id}</td>
                      <td className="num">{fmt(p.people)}</td>
                      <td><TravelCell t={p.baseline} /></td>
                      <td><TravelCell t={p.flood} changed={p.baseline?.hospital_id !== p.flood?.hospital_id} /></td>
                      <td><span className={`badge ${p.status}`}>{STATUS_TEXT[p.status]}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  );
}

function TravelCell({ t, changed }: { t: Travel | null; changed?: boolean }) {
  if (!t) return <span style={{ color: "var(--cut)", fontWeight: 600 }}>None reachable</span>;
  return (
    <span>
      <span className="mono">{t.hospital_id}</span>{" "}
      <span style={{ color: changed ? "var(--seat-text)" : "var(--text-quiet)" }}>{t.distance_km.toFixed(1)} km{changed ? ", rerouted" : ""}</span>
    </span>
  );
}
