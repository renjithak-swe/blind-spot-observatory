/**
 * PlaceObservatoryPage — Screen 03 (03-observatory.jpg), D-VS-1 slice C (D-M04-7).
 * Reached from Screen 02 "Explore this area"; the area travels in memory only (T31).
 * Shows what the connected catalogue holds for the area and period, and says what it does not:
 * failure ≠ no scenes, capped ≠ complete, not connected ≠ nothing observed, scene cloud ≠ area cover.
 * Nothing is registered or saved unless the person asks for it.
 */

import { C } from "../../../shared/theme";
import { useCoverage } from "../../missingness/SceneCoverage";
import { blindSpots, insights } from "../../missingness/Analysis";
import { questionsApi } from "../../questions/api";
import { screenPath } from "../../../shared/navigation";
import { useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { defaultWindow } from "../areaInput";
import { TerrainSummary } from "../components/TerrainSummary";
import { areaLabel, areaPolygon, type Area } from "../../../shared/map/areaGeometry";
import { usePlaceSelection, setPlaceSelection, type Bbox, type CompareCandidate } from "../../../shared/map/placeSelection";
import { handoffApi } from "../../../shared/api/handoff";
import { discoveryApi, describeDiscoveryError, type CandidateItem } from "../../discovery/api";
import { itemThumbnailUrl } from "../../discovery/thumbnailPolicy";
import { investigationsApi } from "../../investigations/api";
import { CandidatePassport } from "../../evidence/components/SensorPassport";
import { useSession } from "../../../shared/api/useSession";
import { useNarrow } from "../../../shared/hooks/useNarrow";
import { Spinner } from "../../../shared/components/Spinner";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../../shared/map/basemap";

// The one connected source (M04). Everything else on the mockup's source list is "not connected".
const PROVIDER = "earth_search";
const COLLECTION = "sentinel2_l2a_collection1";
// Searched too, but kept apart: another sensor (30 m) never joins the Sentinel-2 ribbon, comparison or NDVI.
const LANDSAT = "landsat_c2_l2";
const RADAR = "sentinel_1_grd";
/** Most acquisitions that can be ticked for the Comparison Studio. Differences are still computed in pairs. */
const MAX_COMPARE = 8;
const MAX_ITEMS = 100;  // providers.toml max_items for earth_search; more is refused upstream

export { C };

// ─── helpers ──────────────────────────────────────────────────────────────────
interface Observation {
  key: string;              // acquisition identity, or the item id when the identity is unknown
  identityKnown: boolean;
  items: CandidateItem[];   // scene records (tiles) of one physical acquisition
  first: CandidateItem;
  thumb: string | null;     // only reviewed provider origins (thumbnailPolicy)
  sensor: Sensor;
}

export type Sensor = "s2" | "landsat" | "s1";
const SENSORS: Sensor[] = ["s2", "s1", "landsat"];
const SENSOR_LABEL: Record<Sensor, string> = { s2: "Sentinel-2 L2A", landsat: "Landsat 8/9 (30 m)", s1: "Sentinel-1 radar (metadata only)" };
const SENSOR_DOT: Record<Sensor, string> = { s2: "#2E7D4F", landsat: "#8A5A2B", s1: "#6B55A8" };
const sensorBadge = (o: Observation) => o.sensor === "s2" ? "S2" : o.sensor === "s1" ? "S1" : platformName(o.first).replace(/^Landsat (\d)$/, "L$1");

// Groups scene records by acquisition (T03). An unknown identity is never merged with another record.
function groupObservations(items: CandidateItem[], sensor: Sensor = "s2"): Observation[] {
  const groups = new Map<string, Observation>();
  for (const it of items) {
    const known = it.acquisition_key != null;
    const key = known ? `${sensor}:acq:${it.acquisition_key}` : `${sensor}:item:${it.provider_item_id}`;  // both sensors share one selection
    const g = groups.get(key);
    if (g) { g.items.push(it); g.thumb ??= itemThumbnailUrl(it); }
    else groups.set(key, { key, identityKnown: known, items: [it], first: it, thumb: itemThumbnailUrl(it), sensor });
  }
  return [...groups.values()].sort((a, b) => b.first.acquired_at.localeCompare(a.first.acquired_at));
}


export const formatDate = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
const shortDate = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", timeZone: "UTC" });

export function platformName(item: CandidateItem): string {
  const p = item.platform.value == null ? "" : String(item.platform.value);
  if (!p) return "Platform unknown";
  return p.replace(/^sentinel-(\d)([a-z]?)$/i, (_, n: string, l: string) => `Sentinel-${n}${l.toUpperCase()}`).replace(/^landsat-(\d)$/i, "Landsat $1");
}

export function sceneCloud(item: CandidateItem): string {
  const v = item.scene_cloud_cover.value;
  if (/^sentinel-1/i.test(String(item.platform.value))) return "does not apply (radar sees through cloud)";
  return typeof v === "number" ? `${Math.round(v)}% of the whole scene` : "not reported";
}


class PartialSave extends Error {
  constructor(readonly investigationId: string, cause: unknown) {
    super(`The investigation was created, but its area was not saved: ${cause instanceof Error ? cause.message : String(cause)}`);
  }
}

// ─── Narrow sidebar (matches MapExplorePage) ──────────────────────────────────
const CSP_NAV_ITEMS = [
  { to: "/map", label: "Explore", path: "/map", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><circle cx={11} cy={11} r={9} /><ellipse cx={11} cy={11} rx={4} ry={9} /><line x1={2} y1={11} x2={20} y2={11} /></svg> },
  { to: "/investigations", label: "Investigate", path: "/investigations", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><circle cx={9.5} cy={9.5} r={6} /><line x1={14} y1={14} x2={19} y2={19} /></svg> },
  { to: "/investigations", label: "Contribute", path: "contribute", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><line x1={11} y1={4} x2={11} y2={18} /><line x1={4} y1={11} x2={18} y2={11} /></svg> },
  { to: "/", label: "Learn", path: "learn", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><path d="M4 4h5a2 2 0 0 1 2 2v12a1 1 0 0 0-1-1H4z" /><path d="M18 4h-5a2 2 0 0 0-2 2v12a1 1 0 0 1 1-1h5z" /></svg> },
];

export function NarrowSidebar({ activePath }: { activePath: string }) {
  return (
    <aside style={{
      width: 112, flexShrink: 0, background: C.ink,
      display: "flex", flexDirection: "column", alignItems: "center",
      padding: "20px 0 20px", borderRight: "1px solid rgba(122,158,130,0.15)",
    }}>
      <Link to="/" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8, textDecoration: "none", marginBottom: 28 }}>
        <svg width={52} height={52} viewBox="0 0 52 52" aria-label="BSO home">
          <circle cx={26} cy={26} r={24} fill="none" stroke="rgba(122,158,130,0.4)" strokeWidth={1.2} />
          <circle cx={26} cy={26} r={16} fill="none" stroke="rgba(122,158,130,0.28)" strokeWidth={1} />
          <circle cx={26} cy={26} r={9}  fill="none" stroke="rgba(122,158,130,0.28)" strokeWidth={1} />
          <circle cx={26} cy={26} r={3}  fill="rgba(122,158,130,0.5)" />
        </svg>
        <div style={{ textAlign: "center", lineHeight: 1.2 }}>
          <div style={{ fontSize: 9, letterSpacing: "0.14em", textTransform: "uppercase", color: C.paper, fontWeight: 700 }}>Blind Spot</div>
          <div style={{ fontSize: 9, letterSpacing: "0.14em", textTransform: "uppercase", color: "rgba(245,240,232,0.6)" }}>Observatory</div>
        </div>
      </Link>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "stretch", flex: 1, width: "100%", padding: "0 10px", gap: 4 }}>
        {CSP_NAV_ITEMS.map(item => {
          const active = activePath === item.path || activePath.startsWith(item.path + "/");
          return (
            <Link key={item.label} to={item.to} style={{
              display: "flex", flexDirection: "column", alignItems: "center", gap: 5,
              padding: "10px 8px", borderRadius: 10, textDecoration: "none",
              background: active ? "rgba(122,158,130,0.18)" : "transparent",
              color: active ? C.paper : "rgba(245,240,232,0.42)",
              transition: "background 0.15s, color 0.15s",
            }}>
              {item.icon}
              <span style={{ fontSize: 9, letterSpacing: "0.09em", textTransform: "uppercase", fontWeight: active ? 600 : 400 }}>{item.label}</span>
            </Link>
          );
        })}
      </div>
    </aside>
  );
}

// ─── small pieces ─────────────────────────────────────────────────────────────
function Thumb({ obs, size, round }: { obs: Observation; size: number; round?: boolean }) {
  const [failed, setFailed] = useState(false);
  const box: CSSProperties = { width: size, height: size, borderRadius: round ? "50%" : 6, overflow: "hidden", background: C.ink, flexShrink: 0 };
  if (!obs.thumb || failed) {
    return <div role="img" aria-label="Thumbnail unavailable" title="Thumbnail unavailable" style={{ ...box, display: "flex", alignItems: "center", justifyContent: "center", color: C.muted, fontSize: 9 }}>n/a</div>;
  }
  // An approved image that fails to load is reported as unavailable, not left blank.
  return <div style={box}><img src={obs.thumb} alt="" referrerPolicy="no-referrer" onError={() => setFailed(true)} style={{ width: "100%", height: "100%", objectFit: "cover" }} /></div>;
}

function Section({ title, children, tone }: { title: string; children: ReactNode; tone?: "warn" }) {
  return (
    <section style={{ padding: "14px 16px 12px", borderBottom: `1px solid ${C.line}`, background: tone === "warn" ? "#F3E8D6" : undefined }}>
      <h2 style={{ margin: "0 0 8px", fontSize: 12, fontWeight: 700, color: C.ink, letterSpacing: "0.04em" }}>{title}</h2>
      {children}
    </section>
  );
}

const pill = (on: boolean): CSSProperties => ({
  display: "flex", alignItems: "center", gap: 4, padding: "5px 12px", borderRadius: 7, border: "none",
  fontSize: 11, fontWeight: on ? 700 : 400, fontFamily: "inherit",
  background: on ? C.ink : "transparent", color: on ? C.paper : C.body,
});
const ctrl: CSSProperties = {
  width: 32, height: 32, background: "rgba(245,240,232,0.97)", border: "1px solid rgba(200,216,200,0.6)",
  borderRadius: 7, cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center",
  color: C.ink, boxShadow: "0 2px 6px rgba(26,58,44,0.12)", fontSize: 17, fontFamily: "inherit",
};
const primary: CSSProperties = {
  width: "100%", padding: "9px 14px", borderRadius: 8, background: C.ink, color: C.paper,
  border: "none", cursor: "pointer", fontSize: 12, fontWeight: 600, fontFamily: "inherit", textAlign: "left",
};
export const note: CSSProperties = { fontSize: 11, color: C.body, lineHeight: 1.5, margin: "0 0 6px" };

// ─── Map: area outline, selected scene footprint, selected-observation card ───
function ObservatoryMap({ area, label, selected }: { area: Area; label: string; selected: Observation | null }) {
  const bbox = area.bbox;
  // NDVI and Radar are not drawn on this screen: say so, and say what to do instead (no silent no-op).
  const [notLive, setNotLive] = useState<"ndvi" | "radar" | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const footprints = selected?.items.map((i) => i.footprint).filter((f): f is Record<string, unknown> => f != null) ?? [];
  const fc = { type: "FeatureCollection" as const, features: footprints.map((g) => ({ type: "Feature" as const, geometry: g as unknown as GeoJSON.Geometry, properties: {} })) };
  const fcRef = useRef(fc);
  fcRef.current = fc;

  const fit = () => mapRef.current?.fitBounds([[bbox.w, bbox.s], [bbox.e, bbox.n]], { padding: 60, animate: false });

  useEffect(() => {
    if (!containerRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: { esri: { type: "raster", tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], tileSize: 256, attribution: ESRI_IMAGERY_ATTRIBUTION } },
        layers: [{ id: "base", type: "raster", source: "esri" }],
      },
      center: [(bbox.w + bbox.e) / 2, (bbox.s + bbox.n) / 2],
      zoom: 12,
    });
    const ring = areaPolygon(area).coordinates[0];
    map.on("load", () => {
      map.addSource("footprint", { type: "geojson", data: fcRef.current });
      map.addLayer({ id: "footprint-line", type: "line", source: "footprint", paint: { "line-color": "#E8B04A", "line-width": 1.5 } });
      map.addSource("aoi", { type: "geojson", data: { type: "Feature", geometry: { type: "Polygon", coordinates: [ring] }, properties: {} } });
      map.addLayer({ id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": C.paper, "fill-opacity": 0.07 } });
      map.addLayer({ id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": C.paper, "line-width": 2, "line-dasharray": [4, 2] } });
      map.fitBounds([[bbox.w, bbox.s], [bbox.e, bbox.n]], { padding: 60, animate: false });
    });
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, [area]);

  // The source exists only after "load"; before that, load picks up fcRef.
  const fcKey = selected?.key ?? "";
  useEffect(() => {
    (mapRef.current?.getSource("footprint") as maplibregl.GeoJSONSource | undefined)?.setData(fcRef.current);
  }, [fcKey]);

  const first = selected?.first;
  return (
    <div style={{ flex: 1, position: "relative", overflow: "hidden", minHeight: 320 }}>
      <div ref={containerRef} style={{ position: "absolute", inset: 0 }} />
      <div style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%, -50%)", zIndex: 5, textAlign: "center", pointerEvents: "none" }}>
        <div style={{ fontFamily: "'Playfair Display', Georgia, serif", fontSize: 20, fontWeight: 700, color: C.paper, textShadow: "0 1px 8px rgba(0,0,0,0.6)" }}>{label}</div>
        <div style={{ fontSize: 11, color: "rgba(245,240,232,0.85)", textShadow: "0 1px 4px rgba(0,0,0,0.5)" }}>{areaLabel(area)}</div>
      </div>

      {/* Display modes: only the basemap is drawn on this screen; the rest say why not. */}
      <div style={{ position: "absolute", top: 12, left: "50%", transform: "translateX(-50%)", zIndex: 10, display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
        <div role="group" aria-label="Display mode" style={{ display: "flex", background: "rgba(245,240,232,0.97)", borderRadius: 10, padding: 3, gap: 1, border: "1px solid rgba(200,216,200,0.6)", boxShadow: "0 2px 8px rgba(26,58,44,0.14)" }}>
          <button type="button" aria-pressed="true" style={pill(true)}>True colour</button>
          <button type="button" aria-haspopup="dialog" aria-expanded={notLive === "ndvi"} onClick={() => setNotLive("ndvi")} style={{ ...pill(false), opacity: 0.75 }}>NDVI</button>
          <button type="button" aria-haspopup="dialog" aria-expanded={notLive === "radar"} onClick={() => setNotLive("radar")} style={{ ...pill(false), opacity: 0.75 }}>Radar</button>
        </div>
        {notLive && (
          <div role="dialog" aria-label={notLive === "ndvi" ? "NDVI is not live here" : "Radar is not drawn on this map"}
            onKeyDown={(e) => { if (e.key === "Escape") setNotLive(null); }}
            style={{ maxWidth: 300, background: "rgba(253,250,245,0.98)", border: `1px solid ${C.line}`, borderRadius: 10, padding: "10px 12px", boxShadow: "0 4px 16px rgba(26,58,44,0.25)", fontSize: 12, color: C.ink }}>
            <strong style={{ display: "block", marginBottom: 4 }}>{notLive === "ndvi" ? "NDVI: not live on this screen" : "Radar: not drawn on this map"}</strong>
            {notLive === "ndvi"
              ? "NDVI is a computed product, not a picture. It runs inside a saved investigation: sign in, save this area, register a scene as evidence, then run NDVI from the Map tab."
              : "Sentinel-1 scenes are listed on the left and on the timeline. To see a radar picture of your area, tick a radar scene and another scene, then compare."}
            <button type="button" autoFocus onClick={() => setNotLive(null)} style={{ display: "block", marginTop: 8, padding: "4px 10px", fontSize: 12, borderRadius: 6, border: `1px solid ${C.line}`, background: C.paper, color: C.ink, cursor: "pointer", fontFamily: "inherit" }}>Close</button>
          </div>
        )}
        <span style={{ fontSize: 10, color: C.paper, background: "rgba(26,58,44,0.75)", padding: "2px 8px", borderRadius: 6 }}>
          True colour is the Esri basemap: mixed dates, not evidence
        </span>
      </div>

      <div style={{ position: "absolute", top: 12, right: 12, zIndex: 10, display: "flex", flexDirection: "column", gap: 2 }}>
        <button type="button" aria-label="Zoom in" title="Zoom in" style={ctrl} onClick={() => mapRef.current?.zoomIn()}>+</button>
        <button type="button" aria-label="Zoom out" title="Zoom out" style={ctrl} onClick={() => mapRef.current?.zoomOut()}>−</button>
        <button type="button" aria-label="Fit to area" title="Fit to area" style={{ ...ctrl, fontSize: 12 }} onClick={fit}>⤢</button>
      </div>

      {selected && first && (
        <div aria-label="Selected observation" role="region" style={{ position: "absolute", left: 12, bottom: 12, zIndex: 10, width: 230, background: "rgba(245,240,232,0.97)", borderRadius: 10, padding: 10, boxShadow: "0 2px 10px rgba(26,58,44,0.2)" }}>
          {selected.thumb && <Thumb obs={selected} size={210} />}
          <div style={{ fontSize: 10, color: C.muted, margin: "6px 0 4px" }}>
            {selected.thumb ? "Provider quicklook: whole scene, display only, not evidence" : "No approved quicklook for this scene"}
          </div>
          <div style={{ fontSize: 12, fontWeight: 700, color: C.ink }}>{platformName(first)} · {formatDate(first.acquired_at)}</div>
          <div style={{ fontSize: 11, color: C.body }}>Scene cloud cover: {sceneCloud(first)}{typeof first.scene_cloud_cover.value === "number" && " (scene-wide, not this area)"}</div>
          {footprints.length === 0 && <div style={{ fontSize: 11, color: C.warn }}>Footprint not reported by the provider</div>}
        </div>
      )}
    </div>
  );
}

// ─── Observation Timeline (mockup 03): every connected source on one line, filtered by source ───
// Sources with no connection are listed as such and cannot be ticked: never shown as empty results.
const NOT_CONNECTED: { group: string; items: string[] }[] = [
  { group: "Ground", items: ["Ground sensors", "Field measurements"] },
  { group: "Models", items: ["Weather reanalysis (ERA5)"] },
];

function SourceMenu({ label, open, onToggle, onClose, children }: { label: string; open: boolean; onToggle: () => void; onClose: () => void; children: React.ReactNode }) {
  return (
    <div onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) onClose(); }}>
      <button type="button" aria-haspopup="true" aria-expanded={open} onClick={onToggle}
        style={{ fontSize: 11, padding: "4px 10px", borderRadius: 20, border: `1px solid ${C.line}`, background: open ? C.sel : "transparent", color: C.ink, cursor: "pointer", fontFamily: "inherit" }}>
        {label} ▾
      </button>
      {open && (
        <div role="group" aria-label={`${label} sources`} tabIndex={-1} style={{ position: "absolute", right: 16, bottom: "calc(100% - 6px)", zIndex: 20, width: 260, maxWidth: "calc(100% - 32px)", background: "#FFFDF8", border: `1px solid ${C.line}`, borderRadius: 10, boxShadow: "0 4px 16px rgba(26,58,44,0.25)", padding: "8px 10px", fontSize: 12, color: C.ink }}>
          {children}
        </div>
      )}
    </div>
  );
}

function ObservationTimeline({ observations, selectedKey, onSelect, status }: { observations: Observation[]; selectedKey: string | null; onSelect: (k: string) => void; status: Record<Sensor, string> }) {
  const [asTable, setAsTable] = useState(false);
  const [shown, setShown] = useState<Record<Sensor, boolean>>({ s2: true, landsat: true, s1: true });
  const [menu, setMenu] = useState<string | null>(null);
  const strip = useRef<HTMLDivElement>(null);
  const rows = observations.filter((o) => shown[o.sensor]);
  const all = SENSORS.every((k) => shown[k]);
  const menuProps = (name: string) => ({ label: name, open: menu === name, onToggle: () => setMenu(menu === name ? null : name), onClose: () => setMenu((m) => (m === name ? null : m)) });
  const arrow: React.CSSProperties = { flexShrink: 0, width: 24, height: 24, borderRadius: 12, border: `1px solid ${C.line}`, background: "transparent", color: C.ink, cursor: "pointer", alignSelf: "center", fontFamily: "inherit" };
  return (
    <div style={{ position: "relative", background: C.paper, borderTop: `1px solid ${C.line}`, flexShrink: 0, padding: "10px 16px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
        <h2 style={{ margin: 0, fontSize: 13, fontWeight: 700, color: C.ink, fontFamily: "'Playfair Display', Georgia, serif" }}>Observation Timeline</h2>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", alignItems: "center" }}>
          <button type="button" aria-pressed={all} onClick={() => setShown({ s2: true, landsat: true, s1: true })}
            style={{ fontSize: 11, fontWeight: 600, padding: "4px 12px", borderRadius: 20, border: `1px solid ${C.ink}`, background: all ? C.ink : "transparent", color: all ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit" }}>All sources</button>
          <SourceMenu {...menuProps("Satellites")}>
            {SENSORS.map((k) => (
              <label key={k} style={{ display: "flex", gap: 6, alignItems: "baseline", padding: "3px 0", cursor: "pointer" }}>
                <input type="checkbox" checked={shown[k]} onChange={() => setShown((v) => ({ ...v, [k]: !v[k] }))} />
                <span>{SENSOR_LABEL[k]} <span style={{ color: C.muted }}>({status[k]})</span></span>
              </label>
            ))}
          </SourceMenu>
          {NOT_CONNECTED.map(({ group, items }) => (
            <SourceMenu key={group} {...menuProps(group)}>
              {items.map((i) => (
                <label key={i} style={{ display: "flex", gap: 6, alignItems: "baseline", padding: "3px 0", color: C.muted }}>
                  <input type="checkbox" disabled checked={false} readOnly />
                  <span>{i} (not connected: not searched)</span>
                </label>
              ))}
              <p style={{ margin: "4px 0 0", fontSize: 10, color: C.muted }}>These sources were not searched, so their absence here says nothing about this place.</p>
            </SourceMenu>
          ))}
          <button type="button" aria-pressed={asTable} onClick={() => setAsTable(!asTable)} style={{ fontSize: 11, padding: "4px 10px", borderRadius: 20, border: `1px solid ${C.line}`, background: asTable ? C.ink : "transparent", color: asTable ? C.paper : C.body, cursor: "pointer", fontFamily: "inherit" }}>
            Show as table
          </button>
        </div>
      </div>
      <p style={{ margin: "0 0 6px", fontSize: 10, color: C.muted }}>Satellite scenes only. Weather and ground sources were not searched.</p>
      {rows.length === 0 ? (
        <p role="status" style={{ margin: 0, fontSize: 12, color: C.muted }}>{observations.length === 0 ? "No scenes to show for this area and period." : "No scenes from the chosen sources. Choose All sources to see the rest."}</p>
      ) : asTable ? (
        <div style={{ maxHeight: 200, overflowY: "auto" }}>
          <table style={{ width: "100%", fontSize: 11, color: C.ink, borderCollapse: "collapse" }}>
            <caption style={{ textAlign: "left", fontSize: 10, color: C.muted, paddingBottom: 4 }}>Acquisitions found, newest first. Scene cloud cover describes the whole scene, not this area.</caption>
            <thead><tr>{["Date", "Platform", "Scene records", "Scene cloud (scene-wide)", "Quicklook"].map((h) => <th key={h} scope="col" style={{ textAlign: "left", padding: "3px 6px", borderBottom: `1px solid ${C.line}` }}>{h}</th>)}</tr></thead>
            <tbody>{rows.map((r) => (
              <tr key={r.key} style={{ background: r.key === selectedKey ? C.sel : undefined }}>
                <td style={{ padding: "3px 6px" }}><button type="button" onClick={() => onSelect(r.key)} aria-pressed={r.key === selectedKey} style={{ background: "none", border: "none", padding: 0, color: C.ink, textDecoration: "underline", cursor: "pointer", fontFamily: "inherit", fontSize: 11 }}>{formatDate(r.first.acquired_at)}</button></td>
                <td style={{ padding: "3px 6px" }}>{platformName(r.first)}</td>
                <td style={{ padding: "3px 6px" }}>{r.items.length}{r.identityKnown ? "" : " (identity unknown)"}</td>
                <td style={{ padding: "3px 6px" }}>{sceneCloud(r.first)}</td>
                <td style={{ padding: "3px 6px" }}>{r.thumb ? "yes" : "no"}</td>
              </tr>))}
            </tbody>
          </table>
        </div>
      ) : (
        <div style={{ display: "flex", gap: 4, alignItems: "stretch" }}>
          <button type="button" aria-label="Earlier in the list" style={arrow} onClick={() => strip.current?.scrollBy({ left: -300, behavior: "smooth" })}>‹</button>
          <div ref={strip} role="list" style={{ flex: 1, display: "flex", gap: 4, overflowX: "auto", paddingBottom: 4 }}>
            {rows.map((r) => {
              const on = r.key === selectedKey;
              return (
                <div role="listitem" key={r.key} style={{ flexShrink: 0 }}>
                  <button type="button" aria-pressed={on} onClick={() => onSelect(r.key)}
                    aria-label={`${platformName(r.first)}, ${formatDate(r.first.acquired_at)}`}
                    style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4, width: 72, padding: "6px 0", borderRadius: 8, border: on ? `2px solid ${C.ink}` : "2px solid transparent", background: on ? C.sel : "transparent", cursor: "pointer", fontFamily: "inherit" }}>
                    <span aria-hidden="true" style={{ width: 8, height: 8, borderRadius: 4, background: SENSOR_DOT[r.sensor] }} />
                    <Thumb obs={r} size={40} round />
                    <span style={{ fontSize: 11, fontWeight: 700, color: C.ink }}>{sensorBadge(r)}</span>
                    <span style={{ fontSize: 10, color: C.muted }}>{shortDate(r.first.acquired_at)}</span>
                  </button>
                </div>
              );
            })}
          </div>
          <button type="button" aria-label="Later in the list" style={arrow} onClick={() => strip.current?.scrollBy({ left: 300, behavior: "smooth" })}>›</button>
        </div>
      )}
    </div>
  );
}

// Scenes of a source that is listed apart from Sentinel-2: select to inspect, tick to compare.
function SceneList({ title, note, rows, selectedKey, onSelect, compareKeys, onCompare }: { title: string; note: string; rows: Observation[]; selectedKey: string | null; onSelect: (k: string | null) => void; compareKeys: string[]; onCompare: (k: string) => void }) {
  return (
    <section aria-label={title} style={{ margin: "0 20px 8px" }}>
      <h2 style={{ fontSize: 12, fontWeight: 600, color: C.ink, margin: "6px 0 2px" }}>{title}</h2>
      <p style={{ fontSize: 10, color: C.muted, margin: "0 0 4px" }}>{note}</p>
      <ul style={{ listStyle: "none", margin: 0, padding: 0, fontSize: 11 }}>
        {rows.map((r) => {
          const on = r.key === selectedKey;
          const cloud = r.first.scene_cloud_cover.value;
          return (
            <li key={r.key} style={{ borderBottom: `1px solid ${C.sel}`, display: "flex", alignItems: "center", gap: 6 }}>
              <button type="button" aria-pressed={on} onClick={() => onSelect(on ? null : r.key)}
                style={{ background: on ? C.sel : "none", border: "none", padding: "5px 4px", cursor: "pointer", fontFamily: "inherit", fontSize: 11, color: C.ink, textAlign: "left", width: "100%", borderRadius: 4 }}>
                {formatDate(r.first.acquired_at)} · {platformName(r.first)}{r.sensor === "landsat" && ` · scene cloud ${cloud == null ? "unknown" : `${Math.round(Number(cloud))}%`}`}
              </button>
              <input type="checkbox" aria-label={`Compare ${platformName(r.first)}, ${formatDate(r.first.acquired_at)}`} checked={compareKeys.includes(r.key)}
                disabled={!compareKeys.includes(r.key) && compareKeys.length >= MAX_COMPARE} onChange={() => onCompare(r.key)} />
            </li>
          );
        })}
      </ul>
    </section>
  );
}

// ─── Save (explicit; never automatic) ─────────────────────────────────────────
export function SaveArea({ area, label, region, isLoggedIn, onSaved }: { area: Area; label: string; region: string; isLoggedIn: boolean; onSaved?: (id: string) => void }) {
  const navigate = useNavigate();
  const [title, setTitle] = useState(label);
  const [question, setQuestion] = useState("");
  const geometry = areaPolygon(area);

  const save = useMutation({
    mutationFn: async () => {
      const { investigation_id } = await investigationsApi.create({
        slug: `place-${Date.now()}`, title: title.trim(), questions: question.trim() ? [question.trim()] : [],
      });
      try { await investigationsApi.setAoi(investigation_id, label, geometry); }
      catch (err) { throw new PartialSave(investigation_id, err); }
      return investigation_id;
    },
    onSuccess: (id) => onSaved?.(id),
  });
  // Guest: the area is held server-side for 15 minutes (cookie only) and offered after sign-in (M03-S2).
  const handoff = useMutation({ mutationFn: () => handoffApi.save(geometry, label, region), onSuccess: () => navigate("/handoff") });

  const savedId = save.data;
  if (savedId) {
    return (
      <div role="status">
        <p style={note}>Saved as an investigation. Blind spots and other ways of knowing are worked out there.</p>
        <Link to={screenPath("compare", savedId)} style={{ display: "block", fontSize: 12, color: C.warn, marginBottom: 6 }}>Open the Comparison Studio →</Link>
        <Link to={screenPath("blind-spots", savedId)} style={{ ...primary, display: "block", textDecoration: "none", marginBottom: 6 }}>Open Blind Spot Explorer →</Link>
        <Link to={screenPath("ways-of-knowing", savedId)} style={{ fontSize: 12, color: C.warn }}>Open Many Ways of Knowing →</Link>
      </div>
    );
  }
  if (!isLoggedIn) {
    return (
      <>
        <p style={note}>Blind Spot Explorer and Many Ways of Knowing work on a saved investigation. Sign in to save this area; nothing is saved until you do.</p>
        <button type="button" style={primary} disabled={handoff.isPending} onClick={() => handoff.mutate()}>
          {handoff.isPending ? "Keeping this area…" : "Sign in to save this area →"}
        </button>
        {handoff.error && <ErrorMessage error={handoff.error} />}
      </>
    );
  }
  const partial = save.error instanceof PartialSave ? save.error : null;
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (title.trim()) save.mutate(); }}>
      <p style={note}>Blind Spot Explorer and Many Ways of Knowing work on a saved investigation. Nothing is saved until you press Save.</p>
      <label style={{ display: "block", fontSize: 11, color: C.ink, marginBottom: 6 }}>Investigation title
        <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} style={{ display: "block", width: "100%", boxSizing: "border-box", marginTop: 2, padding: "5px 7px", fontSize: 12, border: `1px solid ${C.line}`, borderRadius: 6 }} />
      </label>
      <label style={{ display: "block", fontSize: 11, color: C.ink, marginBottom: 8 }}>Your question (optional)
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000} style={{ display: "block", width: "100%", boxSizing: "border-box", marginTop: 2, padding: "5px 7px", fontSize: 12, border: `1px solid ${C.line}`, borderRadius: 6 }} />
      </label>
      <button type="submit" style={primary} disabled={save.isPending || !title.trim()}>
        {save.isPending ? "Saving…" : "Save this area as an investigation"}
      </button>
      {partial
        ? <p role="alert" style={{ ...note, color: "#9B2C2C", marginTop: 6 }}>{partial.message} <Link to={`/investigations/${partial.investigationId}`}>Open the investigation to set its area</Link></p>
        : save.error && <ErrorMessage error={save.error} />}
    </form>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────
export function PlaceObservatoryPage() {
  const navigate = useNavigate();
  const selection = usePlaceSelection();
  const narrow = useNarrow();
  const isLoggedIn = !!useSession()?.authenticated;
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [compareKeys, setCompareKeys] = useState<string[]>([]);
  const [leftTab, setLeftTab] = useState<"observations" | "about">("observations");

  // In memory only (T31). No selection (reload, direct link) -> the page asks for a place below.
  const bbox: Bbox = selection?.bbox ?? { w: 0, s: 0, e: 0, n: 0 };
  const area = useMemo<Area>(() => ({ bbox, ring: selection?.ring }), [selection]);  // eslint-disable-line react-hooks/exhaustive-deps
  const label = selection?.label || "Selected area";
  const region = selection?.region ?? "";
  const win = selection?.window ?? defaultWindow();

  // Source list: derived from the public capability registry projection, not hard-coded (G18, D-B-3).
  const registry = useQuery({ queryKey: ["ways-of-knowing", "public", null], queryFn: () => questionsApi.publicWaysOfKnowing(null), staleTime: 60_000 });
  const sourceMethods = (registry.data?.all_methods ?? []).filter((m) => m.pathway === "remote_sensing" || m.pathway === "field_measurement");
  const discovery = useQuery({
    queryKey: ["observatory-discovery", area, win.start, win.end],
    queryFn: ({ signal }) => discoveryApi.search({  // keyed by area: superseded requests abort (T30)
      provider: PROVIDER, collection: COLLECTION,
      aoi: areaPolygon(area),
      datetime: { start: `${win.start}T00:00:00Z`, end: `${win.end}T23:59:59Z` },
      maxItems: MAX_ITEMS,
    }, signal),
    enabled: selection !== null,
    retry: false,
  });

  const landsat = useQuery({
    queryKey: ["observatory-landsat", area, win.start, win.end],
    queryFn: ({ signal }) => discoveryApi.search({
      provider: PROVIDER, collection: LANDSAT, aoi: areaPolygon(area),
      datetime: { start: `${win.start}T00:00:00Z`, end: `${win.end}T23:59:59Z` }, maxItems: MAX_ITEMS,
    }, signal),
    enabled: selection !== null,
    retry: false,
  });
  const landsatRows = groupObservations(landsat.data?.items ?? [], "landsat");
  const landsatItems = landsatRows.flatMap((r) => r.items);
  const landsatCount = landsat.isLoading ? "searching…" : landsat.error ? "unavailable"
    : `${landsat.data?.truncated ? "at least " : ""}${landsatItems.length} scene${landsatItems.length === 1 ? "" : "s"}`;

  const radar = useQuery({
    queryKey: ["observatory-radar", area, win.start, win.end],
    queryFn: ({ signal }) => discoveryApi.search({
      provider: PROVIDER, collection: RADAR, aoi: areaPolygon(area),
      datetime: { start: `${win.start}T00:00:00Z`, end: `${win.end}T23:59:59Z` }, maxItems: MAX_ITEMS,
    }, signal),
    enabled: selection !== null,
    retry: false,
  });
  const radarRows = groupObservations(radar.data?.items ?? [], "s1");
  const radarItems = radarRows.flatMap((r) => r.items);
  const radarCount = radar.isLoading ? "searching…" : radar.error ? "unavailable"
    : `${radar.data?.truncated ? "at least " : ""}${radarItems.length} scene${radarItems.length === 1 ? "" : "s"}`;

  // What the newest listed scenes saw of this area: a fixed mix, so ticking boxes does not re-read masks.
  const newestMix = selection === null ? [] : [...groupObservations(discovery.data?.items ?? []).slice(0, 4), ...radarRows.slice(0, 2), ...landsatRows.slice(0, 2)]
    .map((r) => ({ provider: r.first.provider_id, collection: r.first.collection_id, itemId: r.first.provider_item_id, acquiredAt: r.first.acquired_at, item: r.first }));
  const analysis = useCoverage(selection ? areaPolygon(area) : null, discovery.isLoading || radar.isLoading || landsat.isLoading ? undefined : newestMix);

  if (selection === null) {
    return (
      <main style={{ display: "flex", height: "100vh", alignItems: "center", justifyContent: "center", background: C.paper }}>
        <div style={{ textAlign: "center" }}>
          <p style={{ color: C.muted, marginBottom: 16 }}>No area selected. Areas are kept in this tab only and are not in the link.</p>
          <Link to="/map" style={{ color: C.ink, fontWeight: 600 }}>← Choose an area on the map</Link>
        </div>
      </main>
    );
  }

  const d = discovery.data;
  const items = d?.items ?? [];
  const rows = groupObservations(items);
  const truncated = d?.truncated === true;
  const distinct = d?.distinct_acquisitions ?? rows.length;
  const unknownIdentity = d?.unknown_identity ?? rows.filter((r) => !r.identityKnown).length;
  const observations = [...rows, ...radarRows, ...landsatRows].sort((a, b) => b.first.acquired_at.localeCompare(a.first.acquired_at));
  const selected = observations.find((r) => r.key === selectedKey) ?? null;
  const compareRows = compareKeys.map((k) => observations.find((r) => r.key === k)).filter((r): r is Observation => !!r);
  const latest = rows[0]?.first.acquired_at;
  const period = `${formatDate(`${win.start}T00:00:00Z`)} to ${formatDate(`${win.end}T00:00:00Z`)}`;

  function toggleCompare(k: string) {
    setCompareKeys((prev) => prev.includes(k) ? prev.filter((x) => x !== k) : prev.length < MAX_COMPARE ? [...prev, k] : prev);
  }
  const pick = (r: Observation): CompareCandidate => ({ provider: r.first.provider_id, collection: r.first.collection_id, itemId: r.first.provider_item_id, acquiredAt: r.first.acquired_at, item: r.first });
  // Blind spots are computed for the ticked scenes; with none ticked, the explorer picks the newest itself.
  function shareScenes() {
    if (selection) setPlaceSelection({ ...selection, compare: compareRows.length ? compareRows.map(pick) : undefined });
  }
  function openCompare() {
    if (compareRows.length < 2 || !selection) return;
    setPlaceSelection({ ...selection, compare: compareRows.map(pick) });
    navigate("/explore/compare");
  }

  const discoveryState = discovery.isLoading ? <div style={{ padding: "12px 20px" }}><Spinner label="Searching the Sentinel-2 catalogue…" /></div>
    : discovery.error ? (
      <div role="alert" style={{ margin: "8px 20px", padding: 10, borderRadius: 8, background: "#F8E5E0", fontSize: 12, color: "#7A2E1E", lineHeight: 1.5 }}>
        <strong>Discovery unavailable: this is not the same as no scenes.</strong> {describeDiscoveryError(discovery.error)}
        <div><button type="button" onClick={() => discovery.refetch()} style={{ marginTop: 6, fontSize: 11, padding: "3px 10px", borderRadius: 6, border: "1px solid #7A2E1E", background: "transparent", color: "#7A2E1E", cursor: "pointer" }}>Try again</button></div>
      </div>
    ) : d && items.length === 0 ? (
      <div style={{ padding: "8px 20px", fontSize: 12, color: C.warn, lineHeight: 1.5 }}>
        No Sentinel-2 scenes matched this area and period: a possible observation gap. Not finding scenes is not evidence that nothing is there.
      </div>
    ) : truncated ? (
      <div role="status" style={{ margin: "4px 20px 8px", padding: 8, borderRadius: 8, background: "#F3E8D6", fontSize: 11, color: "#6B4A1A", lineHeight: 1.5 }}>
        At least {items.length} scene records; results are capped at {MAX_ITEMS}, so this list is incomplete. Narrow the period on the map to see all of them.
      </div>
    ) : null;

  const leftPanel = (
    <div style={{ width: narrow ? "auto" : 300, flexShrink: 0, background: C.paper, borderRight: narrow ? undefined : `1px solid ${C.line}`, display: "flex", flexDirection: "column", overflow: narrow ? "visible" : "hidden" }}>
      <div style={{ padding: "14px 20px 10px", flexShrink: 0 }}>
        <Link to="/map" style={{ fontSize: 11, color: C.muted, textDecoration: "none", display: "inline-block", marginBottom: 10 }}>← Back to map</Link>
        <h1 style={{ margin: "0 0 4px", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 24, fontWeight: 700, color: C.ink, lineHeight: 1.15 }}>{label}</h1>
        <div style={{ fontSize: 11, color: C.muted, marginBottom: 4 }}>{areaLabel(area)}{region ? ` • ${region}` : ""}</div>
        <div style={{ fontSize: 11, color: C.body, marginBottom: 4 }}>
          {selection.ring ? "Drawn polygon" : selection.origin === "user" ? "User-defined area" : `Default area around the centre of the searched place "${label}", not its boundary`}
        </div>
        <div style={{ fontSize: 11, color: C.body }}>Period: {period}{selection.window ? "" : " (default: last 5 days)"}</div>
      </div>

      <div role="group" aria-label="Panel" style={{ display: "flex", borderBottom: `1px solid ${C.line}`, padding: "0 20px", flexShrink: 0 }}>
        {(["observations", "about"] as const).map((t) => (
          <button type="button" key={t} aria-pressed={leftTab === t} onClick={() => setLeftTab(t)} style={{
            padding: "7px 10px 6px", fontSize: 12, fontWeight: leftTab === t ? 600 : 400, background: "none", border: "none", cursor: "pointer",
            borderBottom: leftTab === t ? `2px solid ${C.ink}` : "2px solid transparent", marginBottom: -1, color: leftTab === t ? C.ink : C.muted, textTransform: "capitalize", fontFamily: "inherit",
          }}>{t}</button>
        ))}
      </div>

      {leftTab === "about" ? (
        <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px", fontSize: 12, color: C.body, lineHeight: 1.6 }}>
          <p style={{ marginTop: 0 }}>This screen lists what the connected catalogue holds for this area and period. Each system has its own geometry, revisit and detection limits; only one system is connected so far.</p>
          <p style={{ fontStyle: "italic", color: C.muted }}>Non-detection is not absence. Unknown is not zero. Missing is not unchanged.</p>
        </div>
      ) : (
        <div style={{ flex: 1, overflowY: "auto", maxHeight: narrow ? "55vh" : undefined }}>
          <h2 style={{ fontSize: 12, fontWeight: 600, color: C.ink, margin: "10px 20px 6px" }}>What have different systems observed?</h2>
          <ul style={{ listStyle: "none", margin: "0 0 8px", padding: "0 20px", fontSize: 12 }}>
            {sourceMethods.filter((m) => m.id !== "landsat_optical" && m.id !== "sar_radar").map((m) => {  // these have their own rows below
              const searched = m.id === "optical_multispectral" && m.availability === "connected";  // the only source this screen searches
              const status = searched ? (discovery.isLoading ? "searching…" : discovery.error ? "unavailable" : `${truncated ? "at least " : ""}${distinct} acquisition${distinct === 1 ? "" : "s"}`)
                : m.availability === "connected" ? "connected: not searched on this screen"
                : m.availability === "not_connected" ? "not connected: not searched"
                : "needs fieldwork: not a catalogue source";
              return (
                <li key={m.id} style={{ display: "flex", justifyContent: "space-between", gap: 8, padding: "5px 0", borderBottom: `1px solid ${C.sel}`, color: searched ? C.body : C.muted }}>
                  <span style={{ color: searched ? C.ink : C.muted, fontWeight: searched ? 600 : 400 }}>{m.label}</span><span>{status}</span>
                </li>
              );
            })}
            <li data-testid="radar-source" style={{ display: "flex", justifyContent: "space-between", gap: 8, padding: "5px 0", borderBottom: `1px solid ${C.sel}` }}>
              <span style={{ color: C.ink, fontWeight: 600 }}>Sentinel-1 radar</span><span style={{ color: C.body }}>{radarCount}</span>
            </li>
            <li data-testid="landsat-source" style={{ display: "flex", justifyContent: "space-between", gap: 8, padding: "5px 0", borderBottom: `1px solid ${C.sel}` }}>
              <span style={{ color: C.ink, fontWeight: 600 }}>Landsat 8/9 (30 m)</span><span style={{ color: C.body }}>{landsatCount}</span>
            </li>
            {registry.isError && <li style={{ color: C.muted, padding: "5px 0" }}>The source list could not be read; other systems are not shown, which says nothing about them.</li>}
          </ul>
          {discoveryState}
          {radarRows.length > 0 && (
            <SceneList title="Radar scenes" rows={radarRows} selectedKey={selectedKey} onSelect={setSelectedKey} compareKeys={compareKeys} onCompare={toggleCompare}
              note="Select a scene to see its footprint and Sensor Passport. Radar measures surface structure, not colour, and cloud does not block it. A picture appears when you compare it; no radar measurement is computed." />
          )}
          {landsatRows.length > 0 && (
            <SceneList title="Landsat scenes" rows={landsatRows} selectedKey={selectedKey} onSelect={setSelectedKey} compareKeys={compareKeys} onCompare={toggleCompare}
              note="Select a scene to see its footprint and Sensor Passport. Tick it to compare it with other scenes. NDVI can be computed after the scene is registered in a saved investigation. 30 m pixels." />
          )}
          {rows.length > 0 && (
            <>
              <h2 style={{ fontSize: 12, fontWeight: 600, color: C.ink, margin: "6px 20px 2px" }}>Acquisitions</h2>
              <p style={{ fontSize: 10, color: C.muted, margin: "0 20px 4px" }}>Select one to inspect it. Tick 2 to 8 to compare them.</p>
              {rows.map((r) => {
                const on = r.key === selectedKey;
                const date = formatDate(r.first.acquired_at);
                return (
                  <div key={r.key} style={{ display: "flex", alignItems: "center", gap: 8, padding: "6px 20px", background: on ? C.sel : "transparent", borderBottom: `1px solid ${C.sel}` }}>
                    <button type="button" aria-pressed={on} onClick={() => setSelectedKey(on ? null : r.key)}
                      style={{ flex: 1, minWidth: 0, display: "flex", alignItems: "center", gap: 10, background: "none", border: "none", padding: 0, textAlign: "left", cursor: "pointer", fontFamily: "inherit" }}>
                      <Thumb obs={r} size={40} />
                      <span style={{ minWidth: 0 }}>
                        <span style={{ display: "block", fontSize: 12, fontWeight: 600, color: C.ink }}>{platformName(r.first)} · {date}</span>
                        <span style={{ display: "block", fontSize: 10, color: C.muted }}>
                          {r.items.length} scene record{r.items.length === 1 ? "" : "s"}{r.identityKnown ? "" : " · identity unknown"} · scene cloud {sceneCloud(r.first)}
                        </span>
                      </span>
                    </button>
                    <input type="checkbox" aria-label={`Compare ${platformName(r.first)}, ${date}`} checked={compareKeys.includes(r.key)}
                      disabled={!compareKeys.includes(r.key) && compareKeys.length >= MAX_COMPARE} onChange={() => toggleCompare(r.key)} />
                  </div>
                );
              })}
            </>
          )}
        </div>
      )}
    </div>
  );

  const rightPanel = (
    <div style={{ width: narrow ? "auto" : 300, flexShrink: 0, background: C.paper, borderLeft: narrow ? undefined : `1px solid ${C.line}`, display: "flex", flexDirection: "column", overflowY: narrow ? "visible" : "auto" }}>
      <Section title="✦ Key Insights">
        {discovery.isLoading ? <p style={note}>Searching…</p>
          : discovery.error ? <p style={note}>No facts yet: the catalogue search failed, so nothing is known about this area.</p>
          : <ul style={{ ...note, paddingLeft: 16 }}>
              <li>{truncated ? "At least " : ""}{distinct} distinct Sentinel-2 acquisition{distinct === 1 ? "" : "s"} between {period}.</li>
              {latest && <li>Latest acquisition: {formatDate(latest)}.</li>}
              {items.length > rows.length && <li>{items.length} scene records were grouped into acquisitions (one acquisition can span several tiles).</li>}
              {analysis.data && <li><strong>From the {newestMix.length} newest scenes only:</strong></li>}
              {analysis.data && insights(analysis.data).map((f) => <li key={f.title}>{f.text}</li>)}
              {analysis.isLoading && <li>Reading what the newest scenes saw of your area…</li>}
              {unknownIdentity > 0 && <li>{unknownIdentity} scene record{unknownIdentity === 1 ? "" : "s"} could not be matched to an acquisition and {unknownIdentity === 1 ? "is" : "are"} listed separately.</li>}
            </ul>}
      </Section>

      <Section title="Sensor Passport">
        {selected
          ? <>
              <p style={{ ...note, color: C.muted }}>Read live from the provider for {platformName(selected.first)}, {formatDate(selected.first.acquired_at)}. Not registered as evidence.</p>
              <CandidatePassport provider={selected.first.provider_id} collection={selected.first.collection_id} itemId={selected.first.provider_item_id} />
            </>
          : <p style={note}>Select an acquisition to read its Sensor Passport.</p>}
      </Section>

      <Section title="Terrain">
        <TerrainSummary aoi={areaPolygon(area)} />
      </Section>

      <Section title="⚠ Areas of Uncertainty" tone="warn">
        <ul style={{ ...note, paddingLeft: 16 }}>
          <li>{truncated ? `Search incomplete: capped at ${MAX_ITEMS} scene records.` : discovery.error ? "Search failed: coverage of this area is unknown." : "Search covers Sentinel-2 L2A and Landsat 8/9 on Earth Search only."}</li>
          <li>Weather models and ground sensors are not connected. Their absence here says nothing about the place. Radar pixels are not processed here.</li>
          {analysis.data ? blindSpots(analysis.data).map((f) => <li key={f.title}>In the {newestMix.length} newest scenes: {f.text}</li>)
            : <li>{analysis.error ? "What the scenes saw of your area could not be read." : "Scene cloud cover describes the whole scene, not this area."}</li>}
          <li>Sentinel-2's 10 m grid spacing is nominal; effective resolution is coarser and varies.</li>
        </ul>
      </Section>

      <Section title="Next steps">
        <button type="button" style={{ ...primary, marginBottom: 4, opacity: compareRows.length >= 2 ? 1 : 0.5, cursor: compareRows.length >= 2 ? "pointer" : "not-allowed" }}
          disabled={compareRows.length < 2} aria-describedby="compare-reason" onClick={openCompare}>
          Compare observations →
        </button>
        <p id="compare-reason" style={{ ...note, color: C.muted }}>
          {compareRows.length >= 2 ? `Opens the ${compareRows.length} ticked acquisitions side by side.` : `Tick 2 to ${MAX_COMPARE} acquisitions to compare (${compareRows.length} of ${MAX_COMPARE} chosen).`}
        </p>
        <p style={{ ...note, marginTop: 8 }}>
          <Link to="/explore/blind-spots" onClick={shareScenes} style={{ color: C.warn }}>Explore blind spots →</Link>{" · "}
          <Link to="/explore/ways-of-knowing" style={{ color: C.warn }}>Many ways of knowing →</Link>{" · "}
          <Link to="/explore/question-lab" style={{ color: C.warn }}>Ask a question →</Link>
        </p>
        <SaveArea area={area} label={label} region={region} isLoggedIn={isLoggedIn} />
      </Section>
    </div>
  );

  return (
    <div style={{ display: "flex", height: narrow ? "auto" : "100vh", minHeight: "100vh", overflow: narrow ? "visible" : "hidden", fontFamily: "inherit" }}>
      {!narrow && <NarrowSidebar activePath="/map" />}
      <main style={{ flex: 1, minWidth: 0, display: "flex", flexDirection: narrow ? "column" : "row", overflow: narrow ? "visible" : "hidden" }}>
        {leftPanel}
        <div style={{ flex: narrow ? "none" : 1, height: narrow ? "70vh" : undefined, minWidth: 0, display: "flex", flexDirection: "column", overflow: "hidden" }}>
          <ObservatoryMap area={area} label={label} selected={selected} />
          <ObservationTimeline observations={observations} selectedKey={selectedKey} onSelect={setSelectedKey}
            status={{ s2: discovery.isLoading ? "searching…" : discovery.error ? "search failed" : `${distinct} found`, landsat: landsatCount, s1: radarCount }} />
        </div>
        {rightPanel}
      </main>
    </div>
  );
}
