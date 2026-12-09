/**
 * PlaceObservatoryPage — Screen 03 (03-observatory.jpg). Being rebuilt in D-VS-1 slice C.
 * Standalone full-viewport page reached from MapExplorePage "Explore this area".
 * Shows real STAC scenes for the selected bbox. No invented data.
 */

import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { usePlaceSelection, type Bbox } from "../../../shared/map/placeSelection";
import { handoffApi } from "../../../shared/api/handoff";
import { useQuery, useMutation } from "@tanstack/react-query";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { discoveryApi, bboxToPolygon, type CandidateItem } from "../../discovery/api";
import { itemThumbnailUrl } from "../../discovery/thumbnailPolicy";
import { investigationsApi } from "../../investigations/api";
import { useSession } from "../../../shared/api/useSession";
import { Spinner } from "../../../shared/components/Spinner";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../../shared/map/basemap";

// ─── types / helpers ──────────────────────────────────────────────────────────
interface SourceType { label: string; color: string; bg: string; }

function inferType(platform: unknown): SourceType {
  const p = String(platform ?? "").toLowerCase();
  if (p.includes("sentinel-1") || p.includes("s1")) return { label: "Radar",   color: "#6D28D9", bg: "#EDE9FE" };
  if (p.includes("landsat"))                          return { label: "Optical", color: "#065F46", bg: "#D1FAE5" };
  if (p.includes("era5") || p.includes("model"))     return { label: "Model",   color: "#1D4ED8", bg: "#DBEAFE" };
  if (p.includes("sensor") || p.includes("ground"))  return { label: "In-situ", color: "#92400E", bg: "#FEF3C7" };
  return { label: "Optical", color: "#065F46", bg: "#D1FAE5" }; // Sentinel-2 default
}

// Only reviewed provider origins (thumbnailPolicy); null renders the "unavailable" icon.
const getThumb = itemThumbnailUrl;

// An approved image that fails to load is reported as unavailable, not left as a blank box.
function markThumbUnavailable(e: React.SyntheticEvent<HTMLImageElement>) {
  const img = e.currentTarget;
  img.style.display = "none";
  img.parentElement?.setAttribute("role", "img");
  img.parentElement?.setAttribute("aria-label", "Thumbnail unavailable");
  img.parentElement?.setAttribute("title", "Thumbnail unavailable");
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

function bboxArea(b: Bbox): string {
  const midLat = (b.s + b.n) / 2;
  const km2 = (b.e - b.w) * 111 * Math.cos(midLat * Math.PI / 180) * (b.n - b.s) * 111;
  return km2 < 1 ? `${(km2).toFixed(2)} km²` : `${Math.round(km2)} km²`;
}

// ─── Narrow sidebar (matches MapExplorePage) ──────────────────────────────────
const CSP_NAV_ITEMS = [
  { to: "/map", label: "Explore", path: "/map", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><circle cx={11} cy={11} r={9} /><ellipse cx={11} cy={11} rx={4} ry={9} /><line x1={2} y1={11} x2={20} y2={11} /></svg> },
  { to: "/investigations", label: "Investigate", path: "/investigations", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><circle cx={9.5} cy={9.5} r={6} /><line x1={14} y1={14} x2={19} y2={19} /></svg> },
  { to: "/investigations", label: "Contribute", path: "contribute", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"><line x1={11} y1={4} x2={11} y2={18} /><line x1={4} y1={11} x2={18} y2={11} /></svg> },
  { to: "/", label: "Learn", path: "learn", icon: <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"><path d="M4 4h5a2 2 0 0 1 2 2v12a1 1 0 0 0-1-1H4z" /><path d="M18 4h-5a2 2 0 0 0-2 2v12a1 1 0 0 1 1-1h5z" /></svg> },
];

function NarrowSidebar({ activePath }: { activePath: string }) {
  return (
    <aside style={{
      width: 112, flexShrink: 0, background: "#1A3A2C",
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
          <div style={{ fontSize: 9, letterSpacing: "0.14em", textTransform: "uppercase", color: "#F5F0E8", fontWeight: 700 }}>Blind Spot</div>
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
              color: active ? "#F5F0E8" : "rgba(245,240,232,0.42)",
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

// ─── Source badge ─────────────────────────────────────────────────────────────
function SourceBadge({ type }: { type: SourceType }) {
  return (
    <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.06em", padding: "2px 7px", borderRadius: 10, color: type.color, background: type.bg }}>
      {type.label}
    </span>
  );
}

// ─── Observation timeline ─────────────────────────────────────────────────────
type TimelineFilter = "all" | "satellites" | "ground" | "models";

function ObservationTimeline({ items }: { items: CandidateItem[] }) {
  const [filter, setFilter] = useState<TimelineFilter>("all");
  const scrollRef = useRef<HTMLDivElement>(null);

  const filtered = filter === "all" ? items : items; // extend when multi-source

  if (items.length === 0) return null;

  function scroll(dir: 1 | -1) {
    if (scrollRef.current) scrollRef.current.scrollLeft += dir * 160;
  }

  return (
    <div style={{ background: "#F5F0E8", borderTop: "1px solid #D4E4D0", flexShrink: 0, padding: "12px 0 10px" }}>
      {/* Header row */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0 20px", marginBottom: 10 }}>
        <span style={{ fontSize: 13, fontWeight: 700, color: "#1A3A2C", fontFamily: "'Playfair Display', Georgia, serif", letterSpacing: "-0.01em" }}>
          Observation Timeline
        </span>
        <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
          {(["all", "satellites", "ground", "models"] as TimelineFilter[]).map(f => (
            <button key={f} onClick={() => setFilter(f)} style={{
              fontSize: 10, padding: "3px 10px", borderRadius: 20, border: f === "all" ? "none" : "1px solid #D4E4D0",
              background: filter === f ? "#1A3A2C" : "transparent",
              color: filter === f ? "#F5F0E8" : "#4A6B55",
              fontWeight: filter === f ? 700 : 400, cursor: "pointer", fontFamily: "inherit",
              textTransform: f === "all" ? "none" : "capitalize",
            }}>
              {f === "all" ? "All Sources" : f.charAt(0).toUpperCase() + f.slice(1)}
              {f !== "all" && (
                <svg width={8} height={8} viewBox="0 0 8 8" fill="none" stroke="currentColor" strokeWidth={1.2} style={{ marginLeft: 3 }}>
                  <path d="M1 2.5l3 3 3-3" />
                </svg>
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Scrollable items */}
      <div style={{ display: "flex", alignItems: "center", paddingLeft: 12 }}>
        <button onClick={() => scroll(-1)} style={{ background: "none", border: "none", cursor: "pointer", color: "#7A9E82", padding: "4px 8px", flexShrink: 0 }}>
          <svg width={16} height={16} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth={1.5}><path d="M10 4L6 8l4 4" strokeLinecap="round" /></svg>
        </button>

        {/* Track line + nodes */}
        <div ref={scrollRef} style={{ display: "flex", alignItems: "flex-start", gap: 0, overflowX: "auto", paddingBottom: 4, scrollBehavior: "smooth", position: "relative" }}
          className="hide-scrollbar">
          {/* Horizontal connector track — rendered behind nodes */}
          <div style={{ position: "absolute", top: 20, left: 0, right: 0, height: 1.5, background: "#D4E4D0", zIndex: 0 }} />
          {filtered.map((item, i) => {
            const type = inferType(item.platform.value);
            const thumb = getThumb(item);
            const platform = String(item.platform.value ?? "Unknown");
            const abbrev = platform.includes("sentinel-2") ? "S2"
              : platform.includes("sentinel-1") ? "S1"
              : platform.includes("landsat-8") ? "L8"
              : platform.slice(0, 3).toUpperCase();
            const date = new Date(item.acquired_at);
            const dateLabel = `${date.getDate().toString().padStart(2, "0")} ${date.toLocaleString("en-GB", { month: "short" })}`;

            return (
              <div key={item.provider_item_id ?? i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, flexShrink: 0, width: 80, position: "relative", zIndex: 1 }}>
                {/* Colored indicator dot above node */}
                <div style={{ width: 8, height: 8, borderRadius: "50%", background: type.color, boxShadow: `0 0 0 2px #F5F0E8` }} />
                {/* Circular thumbnail */}
                <div style={{ width: 48, height: 48, borderRadius: "50%", overflow: "hidden", border: `2px solid ${type.color}`, flexShrink: 0, background: "#1A3A2C" }}>
                  {thumb
                    ? <img src={thumb} alt={abbrev} referrerPolicy="no-referrer" style={{ width: "100%", height: "100%", objectFit: "cover" }} onError={markThumbUnavailable} />
                    : (
                      <div role="img" aria-label="Thumbnail unavailable" title="Thumbnail unavailable" style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
                        <svg width={24} height={24} viewBox="0 0 24 24" fill="none" stroke={type.color} strokeWidth={1.2}>
                          <rect x={9} y={7} width={6} height={10} rx={1} />
                          <line x1={3} y1={12} x2={9} y2={12} strokeLinecap="round" />
                          <line x1={15} y1={12} x2={21} y2={12} strokeLinecap="round" />
                        </svg>
                      </div>
                    )
                  }
                </div>
                <div style={{ textAlign: "center", lineHeight: 1.3 }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C" }}>{abbrev}</div>
                  <div style={{ fontSize: 10, color: "#7A9E82" }}>{dateLabel}</div>
                </div>
              </div>
            );
          })}
        </div>

        <button onClick={() => scroll(1)} style={{ background: "none", border: "none", cursor: "pointer", color: "#7A9E82", padding: "4px 8px", flexShrink: 0 }}>
          <svg width={16} height={16} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth={1.5}><path d="M6 4l4 4-4 4" strokeLinecap="round" /></svg>
        </button>
      </div>
    </div>
  );
}

// ─── Map with AOI + place label ───────────────────────────────────────────────
function ExploreMap({ bbox, label }: { bbox: Bbox; label: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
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

    const geom = { type: "Polygon" as const, coordinates: [[[bbox.w, bbox.s], [bbox.e, bbox.s], [bbox.e, bbox.n], [bbox.w, bbox.n], [bbox.w, bbox.s]]] };
    map.on("load", () => {
      map.addSource("aoi", { type: "geojson", data: { type: "Feature", geometry: geom, properties: {} } });
      map.addLayer({ id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": "#F5F0E8", "fill-opacity": 0.07 } });
      map.addLayer({ id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": "#F5F0E8", "line-width": 2, "line-dasharray": [4, 2] } });
      map.fitBounds([[bbox.w, bbox.s], [bbox.e, bbox.n]], { padding: 60, animate: false });
    });
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, [bbox]);

  return (
    <div style={{ flex: 1, position: "relative", overflow: "hidden" }}>
      <div ref={containerRef} style={{ position: "absolute", inset: 0 }} />
      {/* Place label — crisp white text directly on map */}
      <div style={{
        position: "absolute", top: "50%", left: "50%", transform: "translate(-50%, -50%)",
        zIndex: 5, textAlign: "center", pointerEvents: "none",
      }}>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 2 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{ width: 6, height: 6, borderRadius: "50%", background: "#F5F0E8" }} />
            <span style={{ fontFamily: "'Playfair Display', Georgia, serif", fontSize: 20, fontWeight: 700, color: "#F5F0E8", textShadow: "0 1px 8px rgba(0,0,0,0.6)", lineHeight: 1 }}>{label}</span>
          </div>
          <span style={{ fontSize: 11, color: "rgba(245,240,232,0.8)", textShadow: "0 1px 4px rgba(0,0,0,0.5)" }}>{bboxArea(bbox)}</span>
        </div>
      </div>

      {/* Top-center: two separate pills */}
      <div style={{ position: "absolute", top: 12, left: "50%", transform: "translateX(-50%)", zIndex: 10, display: "flex", alignItems: "center", gap: 8 }}>
        {/* Layer pill */}
        <div style={{ display: "flex", background: "rgba(245,240,232,0.97)", borderRadius: 10, padding: 3, gap: 1, border: "1px solid rgba(200,216,200,0.6)", boxShadow: "0 2px 8px rgba(26,58,44,0.14)" }}>
          {[
            { key: "tc",    label: "True Colour", globe: true },
            { key: "ndvi",  label: "NDVI" },
            { key: "radar", label: "Radar" },
          ].map(({ key, label: lbl, globe }) => (
            <button key={key} style={{
              display: "flex", alignItems: "center", gap: 4,
              padding: "5px 12px", borderRadius: 7, border: "none", cursor: "pointer",
              fontSize: 11, fontWeight: key === "tc" ? 700 : 400, fontFamily: "inherit",
              background: key === "tc" ? "#1A3A2C" : "transparent",
              color: key === "tc" ? "#F5F0E8" : "#4A6B55",
            }}>
              {globe && <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.2} strokeLinecap="round"><circle cx={6} cy={6} r={5} /><ellipse cx={6} cy={6} rx={2.2} ry={5} /><line x1={1} y1={6} x2={11} y2={6} /></svg>}
              {lbl}
            </button>
          ))}
        </div>
        {/* Compare pill */}
        <button style={{ display: "flex", alignItems: "center", gap: 5, background: "rgba(245,240,232,0.97)", border: "1px solid rgba(200,216,200,0.6)", borderRadius: 10, padding: "6px 14px", fontSize: 11, fontWeight: 500, color: "#1A3A2C", cursor: "pointer", boxShadow: "0 2px 8px rgba(26,58,44,0.14)" }}>
          <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="#4A6B55" strokeWidth={1.2} strokeLinecap="round"><path d="M5 2H2v8h3M7 2h3v8H7" /></svg>
          Compare
          <svg width={8} height={8} viewBox="0 0 8 8" fill="none" stroke="#4A6B55" strokeWidth={1.3}><path d="M1.5 3l2.5 2.5L6.5 3" /></svg>
        </button>
      </div>

      {/* Top-right: 4-button vertical map control stack */}
      <div style={{ position: "absolute", top: 12, right: 12, zIndex: 10, display: "flex", flexDirection: "column", gap: 2 }}>
        {[
          { title: "Fullscreen", content: <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth={1.4} strokeLinecap="round"><path d="M1 5V1h4M8 1h4v4M12 8v4H8M5 12H1V8" /></svg> },
          { title: "Zoom in",   content: <span style={{ fontSize: 17, fontWeight: 300, lineHeight: 1 }}>+</span> },
          { title: "Zoom out",  content: <span style={{ fontSize: 17, fontWeight: 300, lineHeight: 1 }}>−</span> },
          { title: "Locate me", content: <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.4} strokeLinecap="round"><circle cx={7} cy={7} r={3} /><line x1={7} y1={1} x2={7} y2={3.5} /><line x1={7} y1={10.5} x2={7} y2={13} /><line x1={1} y1={7} x2={3.5} y2={7} /><line x1={10.5} y1={7} x2={13} y2={7} /></svg> },
        ].map(btn => (
          <button key={btn.title} title={btn.title} style={{
            width: 32, height: 32, background: "rgba(245,240,232,0.97)", border: "1px solid rgba(200,216,200,0.6)",
            borderRadius: 7, cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center",
            color: "#1A3A2C", boxShadow: "0 2px 6px rgba(26,58,44,0.12)",
          }}>{btn.content}</button>
        ))}
      </div>
    </div>
  );
}

// ─── Main page ────────────────────────────────────────────────────────────────
export function PlaceObservatoryPage() {
  const navigate = useNavigate();
  const selection = usePlaceSelection();
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [leftTab, setLeftTab] = useState<"observations" | "context" | "about">("observations");

  // In memory only (T31). No selection (reload, direct link) -> the page asks for a place below.
  const bbox: Bbox = selection?.bbox ?? { w: 0, s: 0, e: 0, n: 0 };
  const { w, s, e, n } = bbox;
  const label = selection?.label || "Selected area";
  const region = selection?.region ?? "";
  const isLoggedIn = !!useSession()?.authenticated;

  // Rolling 12-month discovery window
  const windowEnd = new Date();
  const windowStart = new Date(windowEnd);
  windowStart.setFullYear(windowStart.getFullYear() - 1);

  const { data: discovery, isLoading: discLoading } = useQuery({
    queryKey: ["studio-discovery", w, s, e, n],
    queryFn: ({ signal }) => discoveryApi.search({  // keyed by area: superseded requests abort (T30)
      provider: "earth_search",  // primary public source, no credentials (M04)
      collection: "sentinel2_l2a_collection1",
      aoi: bboxToPolygon(w, s, e, n),
      datetime: { start: windowStart.toISOString(), end: windowEnd.toISOString() },
      maxItems: 20,
    }, signal),
    enabled: selection !== null,
  });

  const items: CandidateItem[] = discovery?.items ?? [];
  const latestDate = items[0] ? formatDate(items[0].acquired_at) : null;
  const cloudPct = items.length > 0
    ? Math.round(items.reduce((sum, it) => sum + Number(it.scene_cloud_cover.value ?? 0), 0) / items.length)
    : null;

  // Create investigation and go to it
  const createInv = useMutation({
    mutationFn: async () => {
      const slug = `explore-${Date.now()}`;
      const { investigation_id } = await investigationsApi.create({
        slug, title: label,
        questions: [`What do multiple observation systems reveal about ${label}?`],
      });
      // Set AOI after creation
      await investigationsApi.setAoi(investigation_id, label, {
        type: "Polygon", coordinates: [[[w,s],[e,s],[e,n],[w,n],[w,s]]],
      });
      return investigation_id;
    },
    onSuccess: (id) => navigate(`/investigations/${id}`),
  });

  // Guest: save this area server-side (15 min, cookie only) and continue on the sign-in page (M03-S2).
  const startHandoff = useMutation({
    mutationFn: () => handoffApi.save(
      { type: "Polygon", coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]] }, label, region),
    onSuccess: () => navigate("/handoff"),
  });

  function toggleSource(id: string) {
    setSelectedIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  if (selection === null) {
    return (
      <div style={{ display: "flex", height: "100vh", alignItems: "center", justifyContent: "center", background: "#F5F0E8" }}>
        <div style={{ textAlign: "center" }}>
          <p style={{ color: "#7A9E82", marginBottom: 16 }}>No area selected.</p>
          <Link to="/map" style={{ color: "#1A3A2C", fontWeight: 600 }}>← Explore the map</Link>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden", fontFamily: "inherit" }}>
      <NarrowSidebar activePath="/map" />

      {/* Left content panel */}
      <div style={{ width: 300, flexShrink: 0, background: "#F5F0E8", borderRight: "1px solid #D4E4D0", display: "flex", flexDirection: "column", overflow: "hidden" }}>
        {/* Back + title */}
        <div style={{ padding: "14px 20px 10px", flexShrink: 0 }}>
          <Link to="/map" style={{ fontSize: 11, color: "#7A9E82", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4, marginBottom: 10 }}>
            <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.5}><path d="M8 2L4 6l4 4" strokeLinecap="round" /></svg>
            Back to map
          </Link>
          <h1 style={{ margin: "0 0 4px", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 24, fontWeight: 700, color: "#1A3A2C", lineHeight: 1.15, letterSpacing: "-0.01em" }}>
            {label}
          </h1>
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, color: "#7A9E82", marginBottom: 10 }}>
            <svg width={10} height={12} viewBox="0 0 10 12" fill="#B8762A"><path d="M5 0C2.8 0 1 1.8 1 4c0 3 4 8 4 8s4-5 4-8c0-2.2-1.8-4-4-4zm0 5.5a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z" /></svg>
            {bboxArea(bbox)}{region ? ` • ${region}` : ""}
          </div>
          <p style={{ margin: 0, fontSize: 13, color: "#4A6B55", fontStyle: "italic", lineHeight: 1.5, fontFamily: "'Playfair Display', Georgia, serif" }}>
            A vital place, observed through multiple lenses.
          </p>
        </div>

        {/* Sub-tabs */}
        <div style={{ display: "flex", borderBottom: "1px solid #D4E4D0", padding: "0 20px", flexShrink: 0 }}>
          {(["observations", "context", "about"] as const).map(t => (
            <button key={t} onClick={() => setLeftTab(t)} style={{
              padding: "7px 10px 6px", fontSize: 12, fontWeight: leftTab === t ? 600 : 400,
              background: "none", border: "none", cursor: "pointer",
              borderBottom: leftTab === t ? "2px solid #1A3A2C" : "2px solid transparent",
              marginBottom: -1, color: leftTab === t ? "#1A3A2C" : "#7A9E82", textTransform: "capitalize",
            }}>{t}</button>
          ))}
        </div>

        {leftTab === "observations" && (
          <div style={{ flex: 1, overflowY: "auto", display: "flex", flexDirection: "column" }}>
            {/* Source list header */}
            <div style={{ padding: "10px 20px 6px", display: "flex", alignItems: "center", gap: 6 }}>
              <span style={{ fontSize: 12, fontWeight: 600, color: "#1A3A2C" }}>What have different systems observed?</span>
              <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="#B8C8B8" strokeWidth={1.3}>
                <circle cx={7} cy={7} r={6} /><line x1={7} y1={5} x2={7} y2={5.5} strokeLinecap="round" /><line x1={7} y1={7} x2={7} y2={10} strokeLinecap="round" />
              </svg>
            </div>

            {/* Source rows */}
            {discLoading && (
              <div style={{ padding: "12px 20px" }}><Spinner label="Searching catalogues…" /></div>
            )}
            {!discLoading && items.length === 0 && discovery && (
              <div style={{ padding: "12px 20px", fontSize: 12, color: "#B8762A", fontStyle: "italic" }}>
                No scenes found for this area in the last 12 months — possible observation gap.
              </div>
            )}

            {items.map(item => {
              const type = inferType(item.platform.value);
              const thumb = getThumb(item);
              const platform = String(item.platform.value ?? "Unknown");
              const displayName = platform.includes("sentinel-2") ? "Sentinel-2"
                : platform.includes("sentinel-1") ? "Sentinel-1"
                : platform.includes("landsat") ? `Landsat ${platform.split("-").pop()}`
                : platform;
              const sel = selectedIds.has(item.provider_item_id);

              return (
                <button key={item.provider_item_id} onClick={() => toggleSource(item.provider_item_id)} style={{
                  width: "100%", display: "flex", alignItems: "center", gap: 10,
                  padding: "9px 20px", textAlign: "left", fontFamily: "inherit",
                  background: sel ? "#EDE7DA" : "transparent",
                  border: "none", borderBottom: "1px solid #EDE7DA",
                  cursor: "pointer", transition: "background 0.1s",
                }}>
                  {/* Thumbnail */}
                  <div style={{ width: 44, height: 44, borderRadius: 6, overflow: "hidden", background: "#1A3A2C", flexShrink: 0 }}>
                    {thumb
                      ? <img src={thumb} alt={displayName} referrerPolicy="no-referrer" style={{ width: "100%", height: "100%", objectFit: "cover" }} onError={markThumbUnavailable} />
                      : (
                        <div role="img" aria-label="Thumbnail unavailable" title="Thumbnail unavailable" style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center" }}>
                          <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke={type.color} strokeWidth={1.2}>
                            <rect x={6} y={5} width={10} height={12} rx={1} />
                            <line x1={1} y1={11} x2={6} y2={11} strokeLinecap="round" />
                            <line x1={16} y1={11} x2={21} y2={11} strokeLinecap="round" />
                          </svg>
                        </div>
                      )
                    }
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                      <span style={{ fontSize: 13, fontWeight: 600, color: "#1A3A2C" }}>{displayName}</span>
                      <SourceBadge type={type} />
                    </div>
                    <div style={{ fontSize: 10, color: "#7A9E82" }}>
                      {type.label === "Radar" ? "Surface structure" : type.label === "Model" ? "Rainfall & atmosphere" : type.label === "In-situ" ? "Water level" : "Vegetation & surface"}
                    </div>
                  </div>
                  {/* Date + eye */}
                  <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 4, flexShrink: 0 }}>
                    <span style={{ fontSize: 10, color: "#7A9E82" }}>
                      {new Date(item.acquired_at).toLocaleDateString("en-GB", { day: "2-digit", month: "short" }).replace(" ", " ")}
                    </span>
                    <svg width={15} height={15} viewBox="0 0 16 16" fill="none" stroke={sel ? "#1A3A2C" : "#C8D8C8"} strokeWidth={1.3}>
                      <path d="M8 3C4 3 1 8 1 8s3 5 7 5 7-5 7-5-3-5-7-5z" />
                      <circle cx={8} cy={8} r={2} fill={sel ? "#1A3A2C" : "none"} />
                    </svg>
                  </div>
                </button>
              );
            })}

            {/* Bottom dark card */}
            <div style={{ margin: "auto 20px 20px", marginTop: 16, padding: "16px 16px 14px", background: "#1A3A2C", borderRadius: 10 }}>
              {/* Satellite illustration */}
              <div style={{ display: "flex", alignItems: "flex-start", gap: 10, marginBottom: 10 }}>
                <svg width={40} height={40} viewBox="0 0 40 40" style={{ flexShrink: 0 }}>
                  {/* Topographic lines */}
                  <circle cx={20} cy={28} r={10} fill="none" stroke="rgba(122,158,130,0.3)" strokeWidth={1} />
                  <circle cx={20} cy={28} r={6}  fill="none" stroke="rgba(122,158,130,0.4)" strokeWidth={1} />
                  {/* Satellite */}
                  <rect x={15} y={6} width={10} height={14} fill="none" stroke="#7A9E82" strokeWidth={1.2} rx={1} />
                  <line x1={4} y1={13} x2={15} y2={13} stroke="#7A9E82" strokeWidth={2} strokeLinecap="round" />
                  <line x1={25} y1={13} x2={36} y2={13} stroke="#7A9E82" strokeWidth={2} strokeLinecap="round" />
                  <circle cx={20} cy={13} r={2} fill="#7A9E82" />
                </svg>
                <p style={{ margin: 0, fontSize: 12, fontStyle: "italic", color: "rgba(245,240,232,0.75)", fontFamily: "'Playfair Display', Georgia, serif", lineHeight: 1.5 }}>
                  A place. Many perspectives.<br />A more complete picture.
                </p>
              </div>
              <button
                onClick={() => isLoggedIn ? createInv.mutate() : startHandoff.mutate()}
                disabled={createInv.isPending || startHandoff.isPending}
                style={{
                  width: "100%", padding: "9px 14px", borderRadius: 8,
                  background: "rgba(245,240,232,0.1)", border: "1px solid rgba(245,240,232,0.25)",
                  color: "#F5F0E8", cursor: "pointer", fontFamily: "inherit",
                  fontSize: 12, fontWeight: 600, display: "flex", alignItems: "center", justifyContent: "space-between",
                  transition: "background 0.15s",
                }}
              >
                {createInv.isPending ? "Creating investigation…" : isLoggedIn ? "Explore comparison" : "Sign in to analyse this area"}
                <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.5}><line x1={3} y1={7} x2={11} y2={7} /><path d="M7 3l4 4-4 4" /></svg>
              </button>
            </div>
          </div>
        )}

        {leftTab === "context" && (
          <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px" }}>
            <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.6, margin: 0 }}>
              Governance records, data policies and known limitations for the sources in this area.
            </p>
            <div style={{ marginTop: 12, fontSize: 12, color: "#7A9E82", fontStyle: "italic" }}>
              Create an investigation to register limitations and contextual constraints.
            </div>
          </div>
        )}

        {leftTab === "about" && (
          <div style={{ flex: 1, overflowY: "auto", padding: "16px 20px" }}>
            <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.6, margin: 0 }}>
              This view shows how different observation systems describe the same place. Each system has its own measurement geometry, revisit frequency and detection limits.
            </p>
            <p style={{ marginTop: 10, fontSize: 11, color: "#7A9E82", fontStyle: "italic", lineHeight: 1.6 }}>
              Non-detection is not absence. Unknown is not zero. Missing is not unchanged.
            </p>
          </div>
        )}
      </div>

      {/* Center: map + timeline */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
        <ExploreMap bbox={bbox} label={label} />
        <ObservationTimeline items={items} />
      </div>

      {/* Right: insights panel */}
      <div style={{ width: 240, flexShrink: 0, background: "#F5F0E8", borderLeft: "1px solid #D4E4D0", display: "flex", flexDirection: "column", overflowY: "auto" }}>
        {/* Key Insights */}
        <div style={{ padding: "16px 16px 12px", borderBottom: "1px solid #D4E4D0" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em", marginBottom: 10 }}>✦ Key Insights</div>
          {/* Stacked layers illustration — centered */}
          <div style={{ display: "flex", justifyContent: "center", marginBottom: 12 }}>
            <svg width={100} height={56} viewBox="0 0 100 56">
              <ellipse cx={50} cy={48} rx={40} ry={8} fill="#C8E6D0" opacity={0.45} />
              <ellipse cx={50} cy={37} rx={40} ry={8} fill="#7A9E82" opacity={0.6} />
              <ellipse cx={50} cy={26} rx={40} ry={8} fill="#2B5240" opacity={0.8} />
              <ellipse cx={50} cy={15} rx={40} ry={8} fill="#1A3A2C" />
            </svg>
          </div>
          <p style={{ fontSize: 12, color: "#1A3A2C", lineHeight: 1.6, margin: "0 0 8px" }}>
            {items.length > 0
              ? `${items.length} scene${items.length !== 1 ? "s" : ""} available${latestDate ? `, latest ${latestDate}` : ""}.`
              : discLoading ? "Searching for observations…"
              : "No scenes found for this area."}
          </p>
          {cloudPct !== null && (
            <p style={{ fontSize: 11, color: "#4A6B55", lineHeight: 1.5, margin: "0 0 8px" }}>
              Average cloud cover: {cloudPct}% across recent scenes.
            </p>
          )}
          <Link to="/investigations" style={{ fontSize: 11, color: "#B8762A", textDecoration: "none" }}>
            Learn more →
          </Link>
        </div>

        {/* Areas of Uncertainty */}
        <div style={{ padding: "14px 16px 12px", borderBottom: "1px solid #D4E4D0" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 8 }}>
            <svg width={12} height={12} viewBox="0 0 12 12" fill="#B8762A"><path d="M6 1L0 11h12L6 1zm0 2l4.3 7H1.7L6 3zM5.4 6v2.5h1.2V6H5.4zm0 3v1.2h1.2V9H5.4z" /></svg>
            <span style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em" }}>Areas of Uncertainty</span>
          </div>
          {/* Horizontal two-column layout: thumbnail left, copy right */}
          <div style={{ display: "flex", gap: 10, alignItems: "flex-start", marginBottom: 8 }}>
            <div style={{ width: 52, height: 52, flexShrink: 0, borderRadius: 6, overflow: "hidden", background: "linear-gradient(135deg, #B8C8B8 0%, #D4E4D0 50%, #EDE7DA 100%)", display: "flex", alignItems: "center", justifyContent: "center" }}>
              <svg width={28} height={22} viewBox="0 0 28 22" fill="rgba(26,58,44,0.3)">
                <path d="M22 18H6A5 5 0 0 1 6 8h1A6 6 0 0 1 21 10h1a3 3 0 0 1 0 8v2z" />
              </svg>
            </div>
            <p style={{ fontSize: 11, color: "#4A6B55", lineHeight: 1.5, margin: 0 }}>
              {cloudPct !== null && cloudPct > 20
                ? `Cloud cover affects optical imagery in parts of this region.`
                : "Cloud cover, resolution limits and revisit gaps may conceal parts of the picture."}
            </p>
          </div>
          <div style={{ display: "flex", justifyContent: "flex-end" }}>
            <Link to="/investigations" style={{ fontSize: 11, color: "#B8762A", textDecoration: "none" }}>See details →</Link>
          </div>
        </div>

        {/* Ask a Question */}
        <div style={{ padding: "14px 16px 16px" }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: "#1A3A2C", letterSpacing: "0.06em", marginBottom: 8 }}>✦ Ask a Question</div>
          <p style={{ fontSize: 12, color: "#4A6B55", lineHeight: 1.5, margin: "0 0 10px" }}>
            Do you see something different?
          </p>
          <button
            onClick={() => isLoggedIn ? createInv.mutate() : startHandoff.mutate()}
            disabled={createInv.isPending || startHandoff.isPending}
            style={{
              width: "100%", display: "flex", alignItems: "center", justifyContent: "space-between",
              padding: "9px 14px", borderRadius: 8, background: "#1A3A2C", color: "#F5F0E8",
              border: "none", cursor: "pointer", fontSize: 12, fontWeight: 600, fontFamily: "inherit",
            }}
          >
            {isLoggedIn ? "Contribute" : "Sign in to contribute"}
            <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.5}><line x1={3} y1={7} x2={11} y2={7} /><path d="M7 3l4 4-4 4" /></svg>
          </button>
        </div>
      </div>
    </div>
  );
}
