"use client";

import type * as GeoJSON from "geojson";
import { useEffect, useRef, useState } from "react";
import type { Map as MLMap, Marker, Popup, GeoJSONSource, StyleSpecification, ExpressionSpecification, MapLayerMouseEvent } from "maplibre-gl";
import type { Impact, RouteLine } from "@/lib/api";
import { STATUS_TEXT, fmt } from "@/lib/api";
import { reduce } from "@/motion/kit";

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";
const FALLBACK: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: "bg", type: "background", paint: { "background-color": "#eef0f6" } }],
};

const C = {
  route: "#303c85",
  routeHot: "#a6302b",
  closed: "#a6302b",
  major: "#5f6ab0",
  mid: "#8d96cc",
  minor: "#b9bfe0",
  study: "#4251a3",
  ink: "#141729",
};

let stylePromise: Promise<StyleSpecification | string> | null = null;
const baseStyle = () =>
  (stylePromise ??= fetch(STYLE_URL).then(r => (r.ok ? STYLE_URL : FALLBACK), () => FALLBACK));

const fc = (features: GeoJSON.Feature[]): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features });

export interface MapViewProps {
  impact: Impact;
  network: GeoJSON.FeatureCollection | null;
  routes: RouteLine[];
  hot: string | null;
  onHot: (id: string | null) => void;
  height?: number;
  label: string;
}

export function MapView({ impact, network, routes, hot, onHot, height = 560, label }: MapViewProps) {
  const box = useRef<HTMLDivElement>(null);
  const map = useRef<MLMap | null>(null);
  const markers = useRef<Map<string, Marker>>(new Map());
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const hotRef = useRef(onHot);
  hotRef.current = onHot;

  // create the map once per scenario
  useEffect(() => {
    let dead = false;
    let raf = 0;
    const markerSet = markers.current;
    (async () => {
      try {
        const [maplibregl, style] = await Promise.all([import("maplibre-gl"), baseStyle()]);
        maplibregl.setWorkerUrl("/maplibre-gl-worker.mjs");
        if (dead || !box.current) return;
        const m = new maplibregl.Map({
          container: box.current,
          style,
          bounds: impact.bounds as [[number, number], [number, number]],
          fitBoundsOptions: { padding: { top: 72, bottom: 92, left: 40, right: 60 } },
          attributionControl: { compact: true, customAttribution: "Map data © OpenStreetMap contributors (ODbL)" },
          cooperativeGestures: false,
          dragRotate: false,
          pitchWithRotate: false,
        });
        m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
        map.current = m;
        (window as unknown as { __emrMap?: MLMap }).__emrMap = m; // handle for scripted camera moves (demo video)
        const popup: Popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10, maxWidth: "280px" });

        m.on("load", () => {
          if (dead) return;
          quietBase(m);
          m.addSource("network", { type: "geojson", data: network || fc([]) });
          m.addSource("study", { type: "geojson", data: impact.study_area || fc([]) });
          m.addSource("closed", {
            type: "geojson",
            data: fc(impact.closed_roads.map(c => ({ type: "Feature", properties: { reason: c.reason || "", u: c.u, v: c.v }, geometry: { type: "LineString", coordinates: c.coords } }))),
          });
          m.addSource("closed-mid", {
            type: "geojson",
            data: fc(impact.closed_roads.map(c => ({ type: "Feature", properties: { reason: c.reason || "" }, geometry: { type: "Point", coordinates: [(c.coords[0][0] + c.coords[1][0]) / 2, (c.coords[0][1] + c.coords[1][1]) / 2] } }))),
          });
          m.addSource("routes", { type: "geojson", data: fc([]), lineMetrics: true });
          m.addSource("hospitals", {
            type: "geojson",
            data: fc(impact.hospitals.map(h => ({ type: "Feature", properties: { id: h.id }, geometry: { type: "Point", coordinates: [h.lon, h.lat] } }))),
          });

          const zoomW = (a: number, b: number): ExpressionSpecification => ["interpolate", ["linear"], ["zoom"], 11, a, 16, b];
          m.addLayer({ id: "net-minor", type: "line", source: "network", filter: ["==", ["get", "cls"], "minor"], paint: { "line-color": C.minor, "line-width": zoomW(0.4, 1.6), "line-opacity": 0 } });
          m.addLayer({ id: "net-mid", type: "line", source: "network", filter: ["==", ["get", "cls"], "mid"], paint: { "line-color": C.mid, "line-width": zoomW(0.8, 2.6), "line-opacity": 0 } });
          m.addLayer({ id: "net-major", type: "line", source: "network", filter: ["==", ["get", "cls"], "major"], paint: { "line-color": C.major, "line-width": zoomW(1.3, 4), "line-opacity": 0 } });
          m.addLayer({ id: "study", type: "line", source: "study", paint: { "line-color": C.study, "line-width": 1.5, "line-dasharray": [3, 3], "line-opacity": 0.8 } });
          m.addLayer({ id: "routes-case", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": "#ffffff", "line-width": zoomW(4, 8), "line-opacity": 0.9 } });
          m.addLayer({ id: "routes", type: "line", source: "routes", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-width": zoomW(2.2, 5), "line-gradient": gradient(1) } });
          m.addLayer({ id: "routes-hot", type: "line", source: "routes", filter: ["==", ["get", "pickup_id"], ""], layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-color": C.routeHot, "line-width": zoomW(3, 6) } });
          m.addLayer({ id: "closed-case", type: "line", source: "closed", layout: { "line-cap": "round" }, paint: { "line-color": "#ffffff", "line-width": zoomW(7, 13) } });
          m.addLayer({ id: "closed", type: "line", source: "closed", paint: { "line-color": C.closed, "line-width": zoomW(4, 8), "line-dasharray": [1.4, 1] } });
          m.addLayer({ id: "closed-ring", type: "circle", source: "closed-mid", paint: { "circle-radius": 13, "circle-color": "rgba(166,48,43,0.10)", "circle-stroke-color": C.closed, "circle-stroke-width": 2, "circle-stroke-opacity": 0.9 } });
          m.addLayer({ id: "hospitals", type: "circle", source: "hospitals", paint: { "circle-radius": zoomW(3.2, 6), "circle-color": "#ffffff", "circle-stroke-color": C.ink, "circle-stroke-width": zoomW(1.4, 2.2) } });

          // the modelled network draws in: major roads first, then the rest
          const fadeIn = (id: string, to: number, delay: number) => {
            if (reduce.matches) { m.setPaintProperty(id, "line-opacity", to); return; }
            m.setPaintProperty(id, "line-opacity-transition", { duration: 700, delay });
            m.setPaintProperty(id, "line-opacity", to);
          };
          fadeIn("net-major", 0.95, 0);
          fadeIn("net-mid", 0.9, 180);
          fadeIn("net-minor", 0.85, 360);

          // a closed road breathes so the eye finds it; the only perpetual motion on the page
          if (!reduce.matches && impact.closed_roads.length) {
            const t0 = performance.now();
            const tick = (t: number) => {
              if (dead) return;
              const ph = (((t - t0) / 1800) % 1);
              m.setPaintProperty("closed-ring", "circle-radius", 9 + ph * 16);
              m.setPaintProperty("closed-ring", "circle-stroke-opacity", 0.95 * (1 - ph));
              m.setPaintProperty("closed-ring", "circle-color", `rgba(166,48,43,${(0.16 * (1 - ph)).toFixed(3)})`);
              raf = requestAnimationFrame(tick);
            };
            raf = requestAnimationFrame(tick);
          }

          const hover = (layer: string, html: (p: Record<string, string>) => string) => {
            m.on("mousemove", layer, (e: MapLayerMouseEvent) => {
              m.getCanvas().style.cursor = "pointer";
              const f = e.features?.[0];
              if (f) popup.setLngLat(e.lngLat).setHTML(html(f.properties as Record<string, string>)).addTo(m);
            });
            m.on("mouseleave", layer, () => { m.getCanvas().style.cursor = ""; popup.remove(); });
          };
          hover("hospitals", p => `<b>Hospital</b><br><span class="mono">${esc(p.id)}</span>`);
          hover("closed-ring", p => `<b>Road marked closed</b><br>${esc(p.reason || "No reason given")}`);
          hover("closed", p => `<b>Road marked closed</b><br>${esc(p.reason || "No reason given")}`);
          hover("routes", p => `<b>Vehicle <span class="mono">${esc(p.vehicle_id)}</span></b><br>Pickup ${esc(p.pickup_id)} to hospital <span class="mono">${esc(p.hospital_id)}</span><br>${esc(p.distance_km)} km, avoids roads marked closed`);

          // pickup points are printed blocks, the same as the roster beside the map
          for (const p of impact.pickups) {
            const el = document.createElement("button");
            el.type = "button";
            el.className = `pin ${p.status}`;
            el.textContent = p.id.replace(/^\D+-?0*/, "") || p.id;
            el.setAttribute("aria-label", `${p.id}: ${p.people} people, ${STATUS_TEXT[p.status]}`);
            el.addEventListener("mouseenter", () => hotRef.current(p.id));
            el.addEventListener("mouseleave", () => hotRef.current(null));
            el.addEventListener("focus", () => hotRef.current(p.id));
            el.addEventListener("blur", () => hotRef.current(null));
            const mk = new maplibregl.Marker({ element: el })
              .setLngLat([p.lon, p.lat])
              .setPopup(new maplibregl.Popup({ offset: 14, closeButton: false }).setHTML(
                `<b>Pickup ${esc(p.id)}</b><br>${fmt(p.people)} people, ${fmt(p.vulnerable)} vulnerable<br>${esc(STATUS_TEXT[p.status])}` +
                (p.flood ? `<br>Nearest hospital ${p.flood.distance_km} km` : ""),
              ))
              .addTo(m);
            markerSet.set(p.id, mk);
          }
          setReady(true);
        });
      } catch {
        if (!dead) setFailed(true);
      }
    })();
    return () => {
      dead = true;
      cancelAnimationFrame(raf);
      markerSet.forEach(mk => mk.remove());
      markerSet.clear();
      map.current?.remove();
      map.current = null;
      setReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [impact]);

  // the network can arrive after the map
  useEffect(() => {
    const m = map.current;
    if (ready && m && network) (m.getSource("network") as GeoJSONSource | undefined)?.setData(network);
  }, [ready, network]);

  // routes draw on from pickup to hospital
  useEffect(() => {
    const m = map.current;
    if (!ready || !m) return;
    (m.getSource("routes") as GeoJSONSource).setData(fc(routes.map(r => ({
      type: "Feature",
      properties: { vehicle_id: r.vehicle_id, pickup_id: r.pickup_id, hospital_id: r.hospital_id, distance_km: r.distance_km },
      geometry: { type: "LineString", coordinates: r.coords },
    }))));
    if (!routes.length || reduce.matches) { m.setPaintProperty("routes", "line-gradient", gradient(1)); return; }
    let raf = 0;
    const t0 = performance.now(), dur = 1300;
    const step = (t: number) => {
      const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
      m.setPaintProperty("routes", "line-gradient", gradient(e));
      if (k < 1) raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [ready, routes]);

  // hover from the roster lights the pin and its trips
  useEffect(() => {
    markers.current.forEach((mk, id) => mk.getElement().classList.toggle("hot", id === hot));
    const m = map.current;
    if (ready && m) m.setFilter("routes-hot", ["==", ["get", "pickup_id"], hot || ""]);
  }, [hot, ready]);

  return (
    <div className="map" style={{ minHeight: height }} role="region" aria-label={label}>
      <div ref={box} style={{ position: "absolute", inset: 0 }} />
      {!ready && !failed && <div className="map-loading skel" aria-busy="true">Drawing the road network</div>}
      {failed && <div className="map-loading">The map could not load in this browser.</div>}
    </div>
  );
}

function gradient(p: number): ExpressionSpecification {
  if (p >= 0.999) return ["interpolate", ["linear"], ["line-progress"], 0, C.route, 1, C.route];
  const a = Math.max(0.001, p);
  return ["interpolate", ["linear"], ["line-progress"], 0, C.route, a, C.route, Math.min(a + 0.001, 0.9999), "rgba(48,60,133,0)", 1, "rgba(48,60,133,0)"];
}

/** Calm the base map so the model's own network, closures and routes carry the colour. */
function quietBase(m: MLMap) {
  for (const layer of m.getStyle().layers || []) {
    try {
      if (layer.type === "background") m.setPaintProperty(layer.id, "background-color", "#f1f2f7");
      else if (layer.type === "fill" && /water/.test(layer.id)) m.setPaintProperty(layer.id, "fill-color", "#d6dcef");
      else if (layer.type === "line" && /road|highway|street|bridge|tunnel/.test(layer.id)) m.setPaintProperty(layer.id, "line-opacity", 0.35);
      else if (layer.type === "symbol") m.setPaintProperty(layer.id, "text-opacity", /place|city|town|suburb|neighbourhood/.test(layer.id) ? 0.75 : 0.45);
    } catch { /* layer without that property */ }
  }
}

const esc = (s: unknown) => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
