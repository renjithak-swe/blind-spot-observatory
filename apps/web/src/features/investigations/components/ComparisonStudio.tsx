/**
 * ComparisonStudio — multi-source observation explorer.
 *
 * Scientific constraints:
 * - No percentage metrics shown until a real processing job computes them.
 * - Source type derived from evidence_kind + title heuristic (never asserted).
 * - Mixed Optical+Radar triggers an explicit measurement-type warning.
 * - Temporal gap flagged when 2+ sources are selected.
 * - Difference view requires a completed processing job via ComparisonMapView.
 * - Split-screen labels sources by name, never claims they are equivalent.
 */

import { useEffect, useRef, useState, useCallback } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { investigationsApi, type EvidenceSummary } from "../api";
import { ComparisonMapView } from "../../processing/components/ComparisonMapView";
import { Spinner } from "../../../shared/components/Spinner";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../../shared/map/basemap";

// ─── types ───────────────────────────────────────────────────────────────────
interface SourceType { label: string; color: string; bg: string; }
type ViewMode = "single" | "split" | "ndvi";
type LeftTab = "observations" | "context" | "about";

// ─── helpers ─────────────────────────────────────────────────────────────────
function inferSourceType(kind: string, title: string): SourceType {
  const t = title.toLowerCase();
  if (kind === "model_output" || t.includes("era5") || t.includes("weather") || t.includes("model"))
    return { label: "Model", color: "#1D4ED8", bg: "#DBEAFE" };
  if (kind === "in_situ_measurement" || t.includes("ground") || t.includes("sensor") || t.includes("in-situ"))
    return { label: "In-situ", color: "#92400E", bg: "#FEF3C7" };
  if (t.includes("sentinel-1") || t.includes("s1-") || t.includes("sar") || t.includes("radar"))
    return { label: "Radar", color: "#6D28D9", bg: "#EDE9FE" };
  return { label: "Optical", color: "#065F46", bg: "#D1FAE5" };
}

const SATELLITE_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: { esri: { type: "raster", tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], tileSize: 256, attribution: ESRI_IMAGERY_ATTRIBUTION } },
  layers: [{ id: "base", type: "raster", source: "esri" }],
};

function applyAoi(map: maplibregl.Map, geojson: string) {
  try {
    const geom = JSON.parse(geojson);
    const feature = { type: "Feature" as const, geometry: geom, properties: {} };
    if (map.getSource("aoi")) {
      (map.getSource("aoi") as maplibregl.GeoJSONSource).setData(feature);
    } else {
      map.addSource("aoi", { type: "geojson", data: feature });
      map.addLayer({ id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": "#F5F0E8", "fill-opacity": 0.07 } });
      map.addLayer({ id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": "#F5F0E8", "line-width": 1.5, "line-dasharray": [5, 3] } });
    }
    if (geom.type === "Polygon") {
      const coords = geom.coordinates[0] as [number, number][];
      const lons = coords.map((c: [number, number]) => c[0]);
      const lats = coords.map((c: [number, number]) => c[1]);
      map.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]], { padding: 50, animate: false });
    }
  } catch { /* malformed geojson */ }
}

// ─── icons ───────────────────────────────────────────────────────────────────
function SourceIcon({ type, size = 36 }: { type: string; size?: number }) {
  const bg = type === "Radar" ? "#1A1A2E" : type === "Model" ? "#1E3A5F" : type === "In-situ" ? "#2D1810" : "#0A1A10";
  const c = type === "Radar" ? "#A78BFA" : type === "Model" ? "#93C5FD" : type === "In-situ" ? "#FCD34D" : "#6EE7B7";
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" style={{ borderRadius: 6, flexShrink: 0 }}>
      <rect width={36} height={36} fill={bg} rx={6} />
      {type === "Radar" ? (
        <>
          <path d="M12 18 Q12 10 18 10 Q24 10 24 18" fill="none" stroke={c} strokeWidth={1.5} strokeLinecap="round" />
          <path d="M9 18 Q9 7 18 7 Q27 7 27 18" fill="none" stroke={c} strokeWidth={0.8} opacity={0.5} strokeLinecap="round" />
          <circle cx={18} cy={18} r={2} fill={c} />
        </>
      ) : type === "Model" ? (
        <>
          {[10, 16, 22, 28].map(x => <line key={`v${x}`} x1={x} y1={8} x2={x} y2={28} stroke={c} strokeWidth={0.6} opacity={0.6} />)}
          {[10, 16, 22, 28].map(y => <line key={`h${y}`} x1={8} y1={y} x2={28} y2={y} stroke={c} strokeWidth={0.6} opacity={0.6} />)}
          <circle cx={18} cy={18} r={2.5} fill={c} />
        </>
      ) : type === "In-situ" ? (
        <>
          <line x1={18} y1={26} x2={18} y2={12} stroke={c} strokeWidth={1.5} strokeLinecap="round" />
          <path d="M14 15 Q18 11 22 15" fill="none" stroke={c} strokeWidth={1.2} strokeLinecap="round" />
          <path d="M11 18 Q18 8 25 18" fill="none" stroke={c} strokeWidth={0.7} opacity={0.5} strokeLinecap="round" />
          <circle cx={18} cy={12} r={1.5} fill={c} />
        </>
      ) : (
        <>
          <rect x={15} y={13} width={6} height={10} fill="none" stroke={c} strokeWidth={1.2} rx={1} />
          <line x1={8} y1={18} x2={15} y2={18} stroke={c} strokeWidth={1.5} strokeLinecap="round" />
          <line x1={21} y1={18} x2={28} y2={18} stroke={c} strokeWidth={1.5} strokeLinecap="round" />
          <circle cx={18} cy={18} r={1.5} fill={c} />
        </>
      )}
    </svg>
  );
}

function SourceBadge({ type }: { type: SourceType }) {
  return (
    <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.06em", padding: "2px 7px", borderRadius: 10, color: type.color, background: type.bg }}>
      {type.label}
    </span>
  );
}

// ─── Single map ───────────────────────────────────────────────────────────────
function SingleMap({
  aoi,
  label,
  syncRef,
  onMoveEnd,
}: {
  aoi: string | null;
  label?: string;
  syncRef?: React.MutableRefObject<maplibregl.Map | null>;
  onMoveEnd?: (center: maplibregl.LngLat, zoom: number) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: SATELLITE_STYLE,
      center: [78.5, 22.0],
      zoom: 4,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => {
      if (aoi) applyAoi(map, aoi);
    });
    if (onMoveEnd) {
      map.on("moveend", () => onMoveEnd(map.getCenter(), map.getZoom()));
    }
    if (syncRef) syncRef.current = map;
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; if (syncRef) syncRef.current = null; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div style={{ position: "relative", flex: 1, overflow: "hidden" }}>
      <div ref={containerRef} style={{ width: "100%", height: "100%" }} />
      {label && (
        <div style={{
          position: "absolute", top: 12, left: 12, zIndex: 5,
          background: "rgba(26,58,44,0.88)", color: "#F5F0E8",
          padding: "5px 12px", borderRadius: 6, fontSize: 11, fontWeight: 600,
          backdropFilter: "blur(4px)",
        }}>
          {label}
        </div>
      )}
    </div>
  );
}

// ─── Split map (two synced MapLibre canvases) ─────────────────────────────────
function SplitMapArea({
  aoi,
  sourceA,
  sourceB,
}: {
  aoi: string | null;
  sourceA: EvidenceSummary | undefined;
  sourceB: EvidenceSummary | undefined;
}) {
  const mapARef = useRef<maplibregl.Map | null>(null);
  const mapBRef = useRef<maplibregl.Map | null>(null);
  const syncingRef = useRef(false);

  const syncA = useCallback((center: maplibregl.LngLat, zoom: number) => {
    if (syncingRef.current || !mapBRef.current) return;
    syncingRef.current = true;
    mapBRef.current.easeTo({ center, zoom, duration: 0 });
    syncingRef.current = false;
  }, []);

  const syncB = useCallback((center: maplibregl.LngLat, zoom: number) => {
    if (syncingRef.current || !mapARef.current) return;
    syncingRef.current = true;
    mapARef.current.easeTo({ center, zoom, duration: 0 });
    syncingRef.current = false;
  }, []);

  const labelA = sourceA ? sourceA.title.split(/[—–]/)[0].trim().slice(0, 32) : "Source A";
  const labelB = sourceB ? sourceB.title.split(/[—–]/)[0].trim().slice(0, 32) : "Source B";

  const typeA = sourceA ? inferSourceType(sourceA.evidence_kind, sourceA.title) : null;
  const typeB = sourceB ? inferSourceType(sourceB.evidence_kind, sourceB.title) : null;
  const isMixed = typeA && typeB && typeA.label !== typeB.label;

  return (
    <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
      {isMixed && (
        <div style={{ padding: "7px 16px", background: "#FEF3C7", borderBottom: "1px solid #FCD34D", fontSize: 11, color: "#92400E", display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
          <span>⚠</span>
          <span><strong>{typeA.label}</strong> and <strong>{typeB.label}</strong> measure different physical properties — this is a visual juxtaposition, not a scientific equivalence. Acquisition dates may also differ.</span>
        </div>
      )}
      <div style={{ flex: 1, display: "flex", overflow: "hidden" }}>
        <SingleMap aoi={aoi} label={labelA} syncRef={mapARef} onMoveEnd={syncA} />
        {/* Divider */}
        <div style={{ width: 3, background: "#1A3A2C", flexShrink: 0, position: "relative" }}>
          <div style={{
            position: "absolute", top: "50%", left: "50%", transform: "translate(-50%, -50%)",
            width: 24, height: 24, borderRadius: "50%", background: "#1A3A2C",
            border: "2px solid #F5F0E8", display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <svg width={10} height={10} viewBox="0 0 10 10" fill="#F5F0E8">
              <path d="M2 5h6M5 2v6" strokeWidth={1.5} stroke="#F5F0E8" strokeLinecap="round" />
            </svg>
          </div>
        </div>
        <SingleMap aoi={aoi} label={labelB} syncRef={mapBRef} onMoveEnd={syncB} />
      </div>
    </div>
  );
}

// ─── Single satellite map (default view) ─────────────────────────────────────
function SingleSatMap({ aoi }: { aoi: string | null }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: SATELLITE_STYLE,
      center: [78.5, 22.0],
      zoom: 4,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => { if (aoi) applyAoi(map, aoi); });
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, [aoi]);
  return <div ref={containerRef} style={{ flex: 1 }} />;
}

// ─── Observation timeline strip ───────────────────────────────────────────────
function ObservationTimeline({ evidence }: { evidence: EvidenceSummary[] }) {
  if (evidence.length === 0) return null;
  return (
    <div style={{ padding: "10px 20px 12px", background: "rgba(245,240,232,0.98)", borderTop: "1px solid #D4E4D0", flexShrink: 0 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <span style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.08em", textTransform: "uppercase" }}>Observation Timeline</span>
      </div>
      <div style={{ display: "flex", gap: 16, overflowX: "auto", paddingBottom: 2 }}>
        {evidence.slice(0, 10).map(ev => {
          const st = inferSourceType(ev.evidence_kind, ev.title);
          const abbrev = ev.title.split(/[\s\-—]/)[0].slice(0, 3).toUpperCase();
          return (
            <div key={ev.id} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4, flexShrink: 0 }}>
              <div style={{ width: 2, height: 8, background: st.color, borderRadius: 1 }} />
              <SourceIcon type={st.label} size={34} />
              <div style={{ textAlign: "center" }}>
                <div style={{ fontSize: 10, fontWeight: 700, color: "#1A3A2C" }}>{abbrev}</div>
                <div style={{ fontSize: 9, color: "#7A9E82" }}>{st.label}</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ─── Main exported component ──────────────────────────────────────────────────
export function ComparisonStudio({
  investigationId,
  invTitle,
  aoi,
}: {
  investigationId: string;
  invTitle: string;
  aoi: { geometry_geojson: string | null } | null;
}) {
  const navigate = useNavigate();
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [viewMode, setViewMode] = useState<ViewMode>("single");
  const [leftTab, setLeftTab] = useState<LeftTab>("observations");

  const { data: evidence, isLoading } = useQuery({
    queryKey: ["evidence", investigationId],
    queryFn: () => investigationsApi.evidence(investigationId),
  });

  function toggleSource(id: string) {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  const selectedEvidence = evidence?.filter(e => selectedIds.has(e.id)) ?? [];
  const sourceTypes = new Set(selectedEvidence.map(e => inferSourceType(e.evidence_kind, e.title).label));
  const hasMixedTypes = sourceTypes.size > 1;
  const aoiGeojson = aoi?.geometry_geojson ?? null;

  const [sourceA, sourceB] = selectedEvidence;

  return (
    // position:fixed; left:240px covers exactly the main-content area regardless of scroll
    <div style={{
      position: "fixed",
      top: 0,
      left: 240,
      right: 0,
      bottom: 0,
      zIndex: 50,
      display: "flex",
      flexDirection: "column",
      overflow: "hidden",
      background: "#F5F0E8",
      fontFamily: "inherit",
    }}>
      {/* ── Top bar ── */}
      <div style={{
        height: 44, flexShrink: 0, background: "#1A3A2C",
        display: "flex", alignItems: "center", gap: 0, paddingRight: 16,
        borderBottom: "1px solid rgba(245,240,232,0.1)",
      }}>
        <button onClick={() => navigate(`/investigations/${investigationId}`)} style={{
          display: "flex", alignItems: "center", gap: 6, padding: "0 16px", height: "100%",
          background: "none", border: "none", color: "rgba(245,240,232,0.7)", cursor: "pointer",
          fontSize: 12, borderRight: "1px solid rgba(245,240,232,0.1)",
        }}>
          <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.5}><path d="M8 2L4 6l4 4" strokeLinecap="round"/></svg>
          Back
        </button>
        <div style={{ flex: 1, padding: "0 16px" }}>
          <span style={{ fontFamily: "'Playfair Display', Georgia, serif", fontSize: 14, fontWeight: 700, color: "#F5F0E8" }}>{invTitle}</span>
          <span style={{ marginLeft: 8, fontSize: 11, color: "rgba(245,240,232,0.5)" }}>Comparison Studio</span>
        </div>
        {/* View mode toggle */}
        <div style={{ display: "flex", background: "rgba(245,240,232,0.1)", borderRadius: 6, padding: 2, gap: 1 }}>
          {([
            { key: "single" as ViewMode, label: "Single" },
            { key: "split"  as ViewMode, label: "Split" },
            { key: "ndvi"   as ViewMode, label: "NDVI" },
          ]).map(({ key, label }) => (
            <button key={key} onClick={() => setViewMode(key)} style={{
              padding: "4px 12px", borderRadius: 4, border: "none", cursor: "pointer",
              fontSize: 11, fontWeight: viewMode === key ? 700 : 400, fontFamily: "inherit",
              background: viewMode === key ? "rgba(245,240,232,0.2)" : "transparent",
              color: viewMode === key ? "#F5F0E8" : "rgba(245,240,232,0.6)",
              transition: "all 0.15s",
            }}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* ── 3-panel body ── */}
      <div style={{ flex: 1, display: "flex", overflow: "hidden" }}>

        {/* Left: source panel 280px */}
        <div style={{ width: 280, flexShrink: 0, background: "#F5F0E8", borderRight: "1px solid #D4E4D0", display: "flex", flexDirection: "column", overflow: "hidden" }}>
          {/* Sub-tabs */}
          <div style={{ display: "flex", borderBottom: "1px solid #D4E4D0", padding: "0 20px", flexShrink: 0 }}>
            {(["observations", "context", "about"] as LeftTab[]).map(t => (
              <button key={t} onClick={() => setLeftTab(t)} style={{
                padding: "9px 10px 8px", fontSize: 12, fontWeight: leftTab === t ? 600 : 400,
                background: "none", border: "none", cursor: "pointer",
                borderBottom: leftTab === t ? "2px solid #1A3A2C" : "2px solid transparent",
                marginBottom: -1, color: leftTab === t ? "#1A3A2C" : "#7A9E82", textTransform: "capitalize",
              }}>{t}</button>
            ))}
          </div>

          {leftTab === "observations" && (
            <div style={{ flex: 1, overflowY: "auto" }}>
              <div style={{ padding: "12px 20px 6px", fontSize: 12, fontWeight: 600, color: "#1A3A2C" }}>
                What have different systems observed?
              </div>

              {hasMixedTypes && (
                <div style={{ margin: "0 20px 10px", padding: "8px 12px", background: "#FEF3C7", borderRadius: 6, border: "1px solid #FCD34D" }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "#92400E", marginBottom: 2 }}>⚠ Different measurement types selected</div>
                  <div style={{ fontSize: 10, color: "#92400E", lineHeight: 1.5 }}>
                    Radar backscatter and optical radiance are not equivalent. Direct comparison requires explicit method disclosure.
                  </div>
                </div>
              )}

              {selectedEvidence.length >= 2 && (
                <div style={{ margin: "0 20px 10px", padding: "8px 12px", background: "#EDE7DA", borderRadius: 6, border: "1px solid #D4E4D0" }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", marginBottom: 2 }}>⏱ Temporal gap</div>
                  <div style={{ fontSize: 10, color: "#4A6B55", lineHeight: 1.5 }}>
                    Verify acquisition dates before interpreting differences between these {selectedEvidence.length} sources.
                  </div>
                </div>
              )}

              {isLoading && <div style={{ padding: "12px 20px" }}><Spinner label="Loading sources…" /></div>}
              {!isLoading && (!evidence || evidence.length === 0) && (
                <div style={{ padding: "16px 20px", fontSize: 12, color: "#7A9E82", fontStyle: "italic" }}>
                  No evidence registered. Use the Observations tab to discover and register satellite scenes.
                </div>
              )}

              {evidence?.map(ev => {
                const st = inferSourceType(ev.evidence_kind, ev.title);
                const sel = selectedIds.has(ev.id);
                return (
                  <button key={ev.id} onClick={() => toggleSource(ev.id)} style={{
                    width: "100%", display: "flex", alignItems: "center", gap: 10,
                    padding: "10px 20px", textAlign: "left", fontFamily: "inherit",
                    background: sel ? "#EDE7DA" : "transparent",
                    border: "none", borderBottom: "1px solid #EDE7DA",
                    cursor: "pointer", transition: "background 0.1s",
                  }}>
                    <SourceIcon type={st.label} size={36} />
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                        <span style={{ fontSize: 13, fontWeight: 600, color: "#1A3A2C", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {ev.title.split(/[—–]/)[0].trim()}
                        </span>
                        <SourceBadge type={st} />
                      </div>
                      <div style={{ fontSize: 10, color: "#7A9E82" }}>
                        {ev.evidence_kind.replace(/_/g, " ")} · {ev.version_count} version{ev.version_count !== 1 ? "s" : ""}
                      </div>
                    </div>
                    {/* Eye icon */}
                    <svg width={16} height={16} viewBox="0 0 16 16" fill="none" stroke={sel ? "#1A3A2C" : "#C8D8C8"} strokeWidth={1.3}>
                      <path d="M8 3C4 3 1 8 1 8s3 5 7 5 7-5 7-5-3-5-7-5z" />
                      <circle cx={8} cy={8} r={2} fill={sel ? "#1A3A2C" : "none"} />
                    </svg>
                  </button>
                );
              })}

              {/* Contribute invite */}
              <div style={{ margin: "16px 20px 20px", padding: "12px 14px", background: "#1A3A2C", borderRadius: 8 }}>
                <p style={{ margin: "0 0 10px", fontSize: 11, fontStyle: "italic", color: "rgba(245,240,232,0.75)", fontFamily: "'Playfair Display', Georgia, serif", lineHeight: 1.5 }}>
                  Add a perspective satellites alone cannot provide.
                </p>
                <Link to={`/investigations/${investigationId}`} style={{
                  display: "block", textAlign: "center", padding: "7px 14px", borderRadius: 6,
                  background: "rgba(245,240,232,0.1)", border: "1px solid rgba(245,240,232,0.2)",
                  fontSize: 11, color: "#F5F0E8", textDecoration: "none", fontWeight: 600,
                }}>
                  Contribute →
                </Link>
              </div>
            </div>
          )}

          {leftTab === "context" && (
            <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px" }}>
              <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.6, margin: 0 }}>
                Governance records, data policies and known limitations for the sources in this investigation.
              </p>
              <div style={{ marginTop: 12, fontSize: 12, color: "#7A9E82", fontStyle: "italic" }}>
                Add limitations in the Blind Spots tab to surface contextual constraints here.
              </div>
            </div>
          )}

          {leftTab === "about" && (
            <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px" }}>
              <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.6, margin: 0 }}>
                This studio compares how different observation systems describe the same place. Each system has its own measurement geometry, revisit frequency and detection limits.
              </p>
              <p style={{ marginTop: 10, fontSize: 11, color: "#7A9E82", fontStyle: "italic", lineHeight: 1.6 }}>
                Non-detection is not absence. Processing succeeded is not scientific suitability.
              </p>
            </div>
          )}
        </div>

        {/* Center: map + timeline */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", position: "relative" }}>
          {viewMode === "single" && (
            <>
              <SingleSatMap aoi={aoiGeojson} />
              {evidence && evidence.length > 0 && <ObservationTimeline evidence={evidence} />}
            </>
          )}

          {viewMode === "split" && (
            <>
              {selectedEvidence.length < 2 ? (
                <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 12, background: "#0A1A10" }}>
                  <svg width={48} height={48} viewBox="0 0 48 48" fill="none">
                    <rect x={4} y={8} width={18} height={32} rx={2} stroke="#7A9E82" strokeWidth={1.5} />
                    <rect x={26} y={8} width={18} height={32} rx={2} stroke="#4A6B55" strokeWidth={1.5} strokeDasharray="4 2" />
                    <line x1={24} y1={8} x2={24} y2={40} stroke="#7A9E82" strokeWidth={1} strokeDasharray="3 2" />
                  </svg>
                  <p style={{ color: "#7A9E82", fontSize: 13, margin: 0, textAlign: "center", maxWidth: 240, lineHeight: 1.5 }}>
                    Select two sources from the left panel to compare them side by side.
                  </p>
                </div>
              ) : (
                <>
                  <SplitMapArea aoi={aoiGeojson} sourceA={sourceA} sourceB={sourceB} />
                  {evidence && evidence.length > 0 && <ObservationTimeline evidence={evidence} />}
                </>
              )}
            </>
          )}

          {viewMode === "ndvi" && (
            <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
              <div style={{ padding: "9px 16px", background: "#EDE7DA", fontSize: 11, color: "#7A9E82", fontStyle: "italic", borderBottom: "1px solid #D4E4D0", flexShrink: 0 }}>
                NDVI difference — requires a completed processing job and TiTiler (profile: tiler). Processing succeeded ≠ scientific suitability.
              </div>
              <div style={{ flex: 1, overflow: "auto" }}>
                <ComparisonMapView investigationId={investigationId} />
              </div>
            </div>
          )}
        </div>

        {/* Right: insights panel 240px */}
        <div style={{ width: 240, flexShrink: 0, background: "#F5F0E8", borderLeft: "1px solid #D4E4D0", display: "flex", flexDirection: "column", overflowY: "auto" }}>
          {/* Key Insights */}
          <div style={{ padding: "16px 16px 12px", borderBottom: "1px solid #D4E4D0" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em", marginBottom: 10 }}>✦ Key Insights</div>
            <svg width={48} height={32} viewBox="0 0 48 32" style={{ marginBottom: 8, display: "block" }}>
              <ellipse cx={24} cy={26} rx={18} ry={5} fill="#C8E6D0" opacity={0.6} />
              <ellipse cx={24} cy={20} rx={18} ry={5} fill="#7A9E82" opacity={0.7} />
              <ellipse cx={24} cy={14} rx={18} ry={5} fill="#2B5240" />
              <ellipse cx={24} cy={8} rx={18} ry={5} fill="#1A3A2C" />
            </svg>
            <p style={{ fontSize: 12, color: "#1A3A2C", lineHeight: 1.6, margin: "0 0 10px" }}>
              {evidence && evidence.length > 0
                ? `${evidence.length} source${evidence.length !== 1 ? "s" : ""} registered. Register a comparison assessment to surface interpretable insights.`
                : "Add evidence to begin identifying insights."}
            </p>
            <Link to={`/investigations/${investigationId}`} style={{ fontSize: 11, color: "#B8762A", textDecoration: "none" }}>Learn more →</Link>
          </div>

          {/* Areas of Uncertainty */}
          <div style={{ padding: "14px 16px 12px", borderBottom: "1px solid #D4E4D0" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 8 }}>
              <svg width={12} height={12} viewBox="0 0 12 12" fill="#B8762A"><path d="M6 1L0 11h12L6 1zm0 2l4.3 7H1.7L6 3zM5.4 6v2.5h1.2V6H5.4zm0 3v1.2h1.2V9H5.4z"/></svg>
              <span style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em" }}>Areas of Uncertainty</span>
            </div>
            <div style={{ marginBottom: 8, borderRadius: 6, overflow: "hidden", height: 44, background: "linear-gradient(135deg, #B8C8B8 0%, #D4E4D0 50%, #EDE7DA 100%)", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width={28} height={22} viewBox="0 0 28 22" fill="rgba(26,58,44,0.3)">
                <path d="M22 18H6A5 5 0 0 1 6 8h1A6 6 0 0 1 21 10h1a3 3 0 0 1 0 8v2z"/>
              </svg>
            </div>
            <p style={{ fontSize: 11, color: "#4A6B55", lineHeight: 1.5, margin: "0 0 8px" }}>
              Cloud cover, resolution limits, revisit frequency and processing assumptions may conceal parts of the picture.
            </p>
            <Link to={`/investigations/${investigationId}`} style={{ fontSize: 11, color: "#B8762A", textDecoration: "none" }}>See details →</Link>
          </div>

          {/* Ask a Question */}
          <div style={{ padding: "14px 16px 16px" }}>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em", marginBottom: 8 }}>✦ Ask a Question</div>
            <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.5, margin: "0 0 10px" }}>
              Weather records, ground observations and community knowledge fill gaps that satellites miss.
            </p>
            <Link to={`/investigations/${investigationId}`} style={{
              display: "flex", alignItems: "center", justifyContent: "space-between",
              padding: "9px 14px", borderRadius: 8,
              background: "#1A3A2C", color: "#F5F0E8",
              textDecoration: "none", fontSize: 12, fontWeight: 600,
            }}>
              Contribute
              <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.5}><line x1={3} y1={7} x2={11} y2={7}/><path d="M7 3l4 4-4 4"/></svg>
            </Link>
          </div>
        </div>

      </div>
    </div>
  );
}
