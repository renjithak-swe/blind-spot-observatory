import { useEffect, useRef, useState, useCallback } from "react";
import { useNavigate, Link } from "react-router-dom";
import { getPlaceSelection, setPlaceSelection, type Bbox } from "../../../shared/map/placeSelection";
import { useQuery } from "@tanstack/react-query";
import { validateAoi } from "../../../shared/api/aoi";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { discoveryApi, type DiscoverySearchResponse } from "../../discovery/api";
import { Spinner } from "../../../shared/components/Spinner";
import { ImageUnavailable } from "../../../shared/components/ImageUnavailable";
import { OSM_ATTRIBUTION, searchPlaces, type PlaceResult } from "../../../shared/api/places";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../../shared/map/basemap";
import { AreaEditor } from "../components/AreaEditor";
import { areaAround, defaultWindow, parseWindow } from "../areaInput";
import { areaLabel, areaPolygon, boundsOf, centre, handlePositions, moveArea, moveVertex, resizeRect, validateRing, type Area, type Handle, type Pos } from "../../../shared/map/areaGeometry";
import { useNarrow } from "../../../shared/hooks/useNarrow";

// --- Types ---
type NominatimResult = PlaceResult;

// --- Utils ---
/** A square of about 90% of `maxKm2` centred on `b`. Only a proposal: the server checks it again. */
function analysisSquare(b: Bbox, maxKm2: number): Bbox {
  const lat = (b.s + b.n) / 2, lon = (b.w + b.e) / 2;
  const halfKm = Math.sqrt(maxKm2 * 0.9) / 2;
  const dLat = halfKm / 111.32, dLon = halfKm / (111.32 * Math.max(Math.cos((lat * Math.PI) / 180), 0.01));
  return { w: lon - dLon, s: lat - dLat, e: lon + dLon, n: lat + dLat };
}

function fmtLon(v: number) { return `${Math.abs(v).toFixed(2)}° ${v >= 0 ? "E" : "W"}`; }
function fmtLat(v: number) { return `${Math.abs(v).toFixed(2)}° ${v >= 0 ? "N" : "S"}`; }
function relativeDate(iso: string): string {
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;
  if (days < 365) return `${Math.floor(days / 30)} months ago`;
  return `${Math.floor(days / 365)} years ago`;
}

// --- Map tile layer styles ---
const MAP_STYLES = {
  satellite: {
    version: 8 as const,
    sources: { esri: { type: "raster" as const, tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], tileSize: 256, attribution: ESRI_IMAGERY_ATTRIBUTION } },
    layers: [{ id: "base", type: "raster" as const, source: "esri" }],
  },
  terrain: {
    version: 8 as const,
    sources: { carto: { type: "raster" as const, tiles: ["https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors, © CARTO" } },
    layers: [{ id: "base", type: "raster" as const, source: "carto" }],
  },
  map: {
    version: 8 as const,
    sources: { osm: { type: "raster" as const, tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } },
    layers: [{ id: "base", type: "raster" as const, source: "osm" }],
  },
};
type MapLayerKey = keyof typeof MAP_STYLES;

// --- BSO narrow sidebar ---
const NAV_ITEMS = [
  {
    to: "/map", label: "Explore", path: "/map",
    icon: (
      <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round">
        <circle cx={11} cy={11} r={9} />
        <ellipse cx={11} cy={11} rx={4} ry={9} />
        <line x1={2} y1={11} x2={20} y2={11} />
      </svg>
    ),
  },
  {
    to: "/investigations", label: "Investigate", path: "/investigations",
    icon: (
      <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round">
        <circle cx={9.5} cy={9.5} r={6} />
        <line x1={14} y1={14} x2={19} y2={19} />
      </svg>
    ),
  },
  {
    to: "/investigations", label: "Contribute", path: "contribute",
    icon: (
      <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round">
        <line x1={11} y1={4} x2={11} y2={18} />
        <line x1={4} y1={11} x2={18} y2={11} />
      </svg>
    ),
  },
  {
    to: "/", label: "Learn", path: "learn",
    icon: (
      <svg width={22} height={22} viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round">
        <path d="M4 4h5a2 2 0 0 1 2 2v12a1 1 0 0 0-1-1H4z" />
        <path d="M18 4h-5a2 2 0 0 0-2 2v12a1 1 0 0 1 1-1h5z" />
      </svg>
    ),
  },
];

function NarrowSidebar({ activePath }: { activePath: string }) {
  return (
    <aside style={{
      width: 112, flexShrink: 0,
      background: "linear-gradient(to bottom, #14281F 0%, #182F23 45%, #1E3B28 85%, #22402E 100%)",
      display: "flex", flexDirection: "column", alignItems: "center",
      padding: "20px 0 0", position: "relative", overflow: "hidden",
    }}>
      {/* BSO emblem + wordmark */}
      <Link to="/" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8, textDecoration: "none", marginBottom: 24 }}>
        <svg width={48} height={48} viewBox="0 0 48 48" aria-label="BSO home">
          <circle cx={24} cy={24} r={22} fill="none" stroke="rgba(122,158,130,0.45)" strokeWidth={1.2} />
          <circle cx={24} cy={24} r={15} fill="none" stroke="rgba(122,158,130,0.3)" strokeWidth={1} />
          <circle cx={24} cy={24} r={8}  fill="none" stroke="rgba(122,158,130,0.3)" strokeWidth={1} />
          <circle cx={24} cy={24} r={2.5} fill="rgba(122,158,130,0.6)" />
          {/* Satellite arm */}
          <line x1={24} y1={2} x2={24} y2={8} stroke="rgba(122,158,130,0.4)" strokeWidth={1} strokeLinecap="round" />
          <rect x={20} y={6} width={8} height={4} rx={1} fill="none" stroke="rgba(122,158,130,0.4)" strokeWidth={0.8} />
        </svg>
        <div style={{ textAlign: "center", lineHeight: 1.25 }}>
          <div style={{ fontSize: 8.5, letterSpacing: "0.14em", textTransform: "uppercase", color: "#F5F0E8", fontWeight: 700 }}>Blind Spot</div>
          <div style={{ fontSize: 8.5, letterSpacing: "0.14em", textTransform: "uppercase", color: "rgba(245,240,232,0.55)" }}>Observatory</div>
        </div>
      </Link>

      {/* Nav items */}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "stretch", flex: 1, width: "100%", padding: "0 10px", gap: 2, position: "relative", zIndex: 1 }}>
        {NAV_ITEMS.map(item => {
          const active = activePath === item.path || activePath.startsWith(item.path + "/");
          return (
            <Link key={item.label} to={item.to} style={{
              display: "flex", flexDirection: "column", alignItems: "center", gap: 5,
              padding: "11px 8px", borderRadius: 12, textDecoration: "none",
              background: active ? "rgba(245,240,232,0.13)" : "transparent",
              color: active ? "#F5F0E8" : "rgba(245,240,232,0.38)",
              transition: "background 0.15s, color 0.15s",
            }}>
              {item.icon}
              <span style={{ fontSize: 9.5, letterSpacing: "0.04em", fontWeight: active ? 600 : 400 }}>
                {item.label}
              </span>
            </Link>
          );
        })}
      </div>

      {/* Forest/mountain silhouette — fills lower third with fade */}
      <svg viewBox="0 0 112 200" preserveAspectRatio="xMidYMax meet"
        style={{ position: "absolute", bottom: 0, left: 0, width: "100%", height: 230, pointerEvents: "none" }}>
        <defs>
          <linearGradient id="railFade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#14281F" stopOpacity={1} />
            <stop offset="55%" stopColor="#14281F" stopOpacity={0} />
          </linearGradient>
        </defs>
        <path d="M0 200 L0 135 L14 108 L28 122 L42 94 L57 112 L70 84 L84 104 L98 80 L112 100 L112 200 Z" fill="#3A6648" opacity={0.65} />
        <path d="M0 200 L0 152 L20 138 L36 148 L50 130 L66 142 L82 126 L98 136 L112 122 L112 200 Z" fill="#2E5A3C" opacity={0.55} />
        <path d="M0 200 L0 168 L28 155 L48 163 L68 152 L88 160 L112 148 L112 200 Z" fill="#4A7055" opacity={0.5} />
        {/* gradient fade from rail bg color downward, blending into illustration */}
        <rect x={0} y={0} width={112} height={200} fill="url(#railFade)" />
      </svg>

      {/* Tagline — over lower illustration, high-contrast warm cream */}
      <div style={{ padding: "12px 14px 18px", position: "relative", zIndex: 1 }}>
        <p style={{
          margin: 0, fontSize: 12, fontStyle: "italic", lineHeight: 1.4, textAlign: "left",
          color: "#F4EFE6", fontFamily: "'Playfair Display', Georgia, serif",
          textShadow: "0 1px 8px rgba(10,20,14,0.95), 0 0 3px rgba(10,20,14,0.85)",
        }}>
          Explore a place.<br />Question what<br />we observe.
        </p>
      </div>
    </aside>
  );
}


// --- Main page ---
export function MapExplorePage() {
  const navigate = useNavigate();
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const areaRef = useRef<Area | null>(null);
  const drawingRef = useRef<Pos[] | null>(null);  // points of the polygon being drawn, or null when not drawing
  // Layers menu: catalogue footprints of the discovered scenes (real data, off by default).
  const footprintsRef = useRef<GeoJSON.FeatureCollection>({ type: "FeatureCollection", features: [] });
  const showFootprintsRef = useRef(false);
  const labelMarkerRef = useRef<maplibregl.Marker | null>(null);

  const [area, setArea] = useState<Area | null>(null);
  const bbox = area?.bbox ?? null;
  const [drawing, setDrawing] = useState<Pos[] | null>(null);
  const [shapeError, setShapeError] = useState<string | null>(null);
  const [placeLabel, setPlaceLabel] = useState<string>("");
  const [placeRegion, setPlaceRegion] = useState<string>("");
  const [panelMode, setPanelMode] = useState<"idle" | "results" | "selected">("idle");
  const [searchInput, setSearchInput] = useState("");
  const [searchResults, setSearchResults] = useState<NominatimResult[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [searchNote, setSearchNote] = useState<string | null>(null);
  const [focused, setFocused] = useState(-1);
  const [mapLayer, setMapLayer] = useState<MapLayerKey>("satellite");
  const [drawCardDismissed, setDrawCardDismissed] = useState(false);
  const [origin, setOrigin] = useState<"place" | "user">("user");
  const [showFootprints, setShowFootprints] = useState(false);
  const [layersOpen, setLayersOpen] = useState(false);
  // Where the selected area is relative to the current view: its edges can be off screen after a zoom.
  const [areaView, setAreaView] = useState<"visible" | "inside" | "away">("visible");
  const narrow = useNarrow();
  // 02-05 inquiry window: default the last 5 days; refused (not repaired) when invalid.
  const [winStart, setWinStart] = useState(() => getPlaceSelection()?.window?.start ?? defaultWindow().start);
  const [winEnd, setWinEnd] = useState(() => getPlaceSelection()?.window?.end ?? defaultWindow().end);
  const win = parseWindow(winStart, winEnd);
  const windowOk = typeof win !== "string";

  // STAC discovery
  // Keyed by the selected area (T30): selecting another area cancels the in-flight request and an
  // answer for an earlier area is never shown for the current one.
  const discovery = useQuery<DiscoverySearchResponse, Error>({
    queryKey: ["explore-discovery", area, winStart, winEnd],
    queryFn: ({ signal }) => discoveryApi.search({
      provider: "earth_search", collection: "sentinel2_l2a_collection1",  // primary public source, no credentials (M04)
      aoi: areaPolygon(area!),
      datetime: { start: `${winStart}T00:00:00Z`, end: `${winEnd}T23:59:59Z` },
      maxItems: 50,
    }, signal),
    enabled: bbox !== null && windowOk,
  });
  const aoiCheck = useQuery({
    queryKey: ["aoi-validate", area],
    queryFn: ({ signal }) => validateAoi(areaPolygon(area!) as GeoJSON.Polygon, signal),
    enabled: area !== null,
  });
  const ndviCheck = aoiCheck.data?.analysis["sentinel2_ndvi"];

  function updateAreaView() {
    const map = mapRef.current, b = areaRef.current?.bbox;
    if (!map || !b) { setAreaView("visible"); return; }
    const v = map.getBounds();
    const meets = !(b.e < v.getWest() || b.w > v.getEast() || b.n < v.getSouth() || b.s > v.getNorth());
    const around = b.w <= v.getWest() && b.e >= v.getEast() && b.s <= v.getSouth() && b.n >= v.getNorth();
    setAreaView(!meets ? "away" : around ? "inside" : "visible");
  }
  function showArea() {
    const b = areaRef.current?.bbox;
    if (b) mapRef.current?.fitBounds([[b.w, b.s], [b.e, b.n]], { padding: 60, duration: 600 });
  }

  // Selection overlay. The source and layers are added on every "style.load" (initial style and
  // each basemap switch); after that a selection only updates the data. Guarding on
  // isStyleLoaded() instead skipped the overlay while basemap tiles were still loading.
  function selectionData(a: Area | null): GeoJSON.Feature | GeoJSON.FeatureCollection {
    return a ? { type: "Feature", geometry: areaPolygon(a), properties: {} } : { type: "FeatureCollection", features: [] };
  }
  // White handles: the eight sides and corners of a rectangle, or the vertices of a drawn polygon.
  function handleData(a: Area | null): GeoJSON.FeatureCollection {
    if (!a) return { type: "FeatureCollection", features: [] };
    const pts: { pos: Pos; props: Record<string, string | number> }[] = a.ring
      ? a.ring.map((pos, i) => ({ pos, props: { i } }))
      : (Object.entries(handlePositions(a.bbox)) as [Handle, Pos][]).map(([h, pos]) => ({ pos, props: { h } }));
    return { type: "FeatureCollection", features: pts.map(({ pos, props }) => ({ type: "Feature", geometry: { type: "Point", coordinates: pos }, properties: props })) };
  }
  // The polygon being drawn: its points and the line through them.
  function draftData(pts: Pos[] | null, cursor?: Pos): GeoJSON.FeatureCollection {
    const features: GeoJSON.Feature[] = [];
    if (pts && pts.length > 0) {
      const line = cursor ? [...pts, cursor] : pts;
      if (line.length > 1) features.push({ type: "Feature", geometry: { type: "LineString", coordinates: line }, properties: {} });
      pts.forEach((pos, i) => features.push({ type: "Feature", geometry: { type: "Point", coordinates: pos }, properties: { first: i === 0 } }));
    }
    return { type: "FeatureCollection", features };
  }

  function applyMapSelection(map: maplibregl.Map, a: Area) {
    (map.getSource("selection") as maplibregl.GeoJSONSource | undefined)?.setData(selectionData(a));
    (map.getSource("handles") as maplibregl.GeoJSONSource | undefined)?.setData(handleData(a));
  }

  const selectArea = useCallback((a: Area, label: string, region?: string, fit = true, from: "place" | "user" = "user") => {
    const b = a.bbox;
    setArea(a);
    setOrigin(from);
    areaRef.current = a;
    setShapeError(null);
    setPlaceLabel(label);
    setPlaceRegion(region ?? "");
    setPanelMode("selected");
    setDrawCardDismissed(false);
    const map = mapRef.current;
    if (!map) return;
    applyMapSelection(map, a);
    updateAreaView();
    if (fit) map.fitBounds([[b.w, b.s], [b.e, b.n]], { padding: 60, animate: true, duration: 900 });
    // Place-name label marker at the centre of the shape
    labelMarkerRef.current?.remove();
    const el = document.createElement("div");
    el.style.cssText = "font-family:'Playfair Display',Georgia,serif;font-size:20px;font-weight:700;color:#F5F0E8;text-shadow:0 1px 6px rgba(0,0,0,0.65);pointer-events:none;white-space:nowrap;";
    el.textContent = label;
    labelMarkerRef.current = new maplibregl.Marker({ element: el, anchor: "center" })
      .setLngLat(centre(a))
      .addTo(map);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const selectBbox = useCallback((b: Bbox, label: string, region?: string, fit = true, from: "place" | "user" = "user") =>
    selectArea({ bbox: b }, label, region, fit, from), [selectArea]);

  // Nominatim search
  async function doSearch() {
    if (!searchInput.trim()) return;
    setSearchLoading(true);
    setSearchError(null);
    setSearchNote(null);
    setFocused(-1);
    try {
      const res = await searchPlaces(searchInput.trim());
      const data = res.results;
      setSearchResults(data);
      setPanelMode(data.length > 0 ? "results" : "idle");
      setSearchNote(res.matched_query ? `No exact match for “${searchInput.trim()}”. Showing places for “${res.matched_query}” instead: pick one, then move the square onto your spot.` : null);
      if (data.length === 0) setSearchError("No places found, even for a shorter version of the name. Try a nearby town or enter coordinates.");
    } catch (e) {
      setSearchError(e instanceof Error ? `${e.message} Try entering coordinates.` : "Search unavailable. Try entering coordinates.");
    } finally {
      setSearchLoading(false);
    }
  }

  function pickResult(r: NominatimResult) {
    // A small default square around the place's centre, never the place's own (often city-sized)
    // extent. The person moves or resizes it; the place's extent is not an analysis area.
    const lon = Number(r.lon), lat = Number(r.lat);
    const b = areaAround(lon, lat);
    const parts = r.display_name.split(",");
    const label = parts[0].trim();
    const region = parts.slice(1, 3).join(",").trim();
    setSearchInput(label);
    setSearchResults([]);
    selectBbox(b, label, region, true, "place");
  }

  function handleKeyDown(ev: React.KeyboardEvent) {
    if (panelMode !== "results" || searchResults.length === 0) {
      if (ev.key === "Enter") { ev.preventDefault(); doSearch(); }
      return;
    }
    if (ev.key === "ArrowDown") { ev.preventDefault(); setFocused(f => Math.min(f + 1, searchResults.length - 1)); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); setFocused(f => Math.max(f - 1, -1)); }
    else if (ev.key === "Enter") { ev.preventDefault(); if (focused >= 0) pickResult(searchResults[focused]); else doSearch(); }
    else if (ev.key === "Escape") { setPanelMode("idle"); setFocused(-1); }
  }

  // ── Draw polygon ──
  function setDraft(pts: Pos[] | null) {
    drawingRef.current = pts;
    setDrawing(pts);
    (mapRef.current?.getSource("draft") as maplibregl.GeoJSONSource | undefined)?.setData(draftData(pts));
    const map = mapRef.current;
    if (map) { if (pts) map.doubleClickZoom.disable(); else map.doubleClickZoom.enable(); map.getCanvas().style.cursor = pts ? "crosshair" : ""; }
  }
  function startDrawing() { setShapeError(null); setDraft([]); }
  function cancelDrawing() { setShapeError(null); setDraft(null); }
  function addDrawPoint(p: Pos) { setShapeError(null); setDraft([...(drawingRef.current ?? []), p]); }
  function undoDrawPoint() { setShapeError(null); setDraft((drawingRef.current ?? []).slice(0, -1)); }
  function finishDrawing() {
    const pts = drawingRef.current;
    if (!pts) return;
    const why = validateRing(pts);
    if (why) { setShapeError(why); return; }  // stay in drawing mode: the person fixes it or cancels
    const ring = pts, a: Area = { bbox: boundsOf(ring), ring };
    const c = centre(a);
    setDraft(null);
    selectArea(a, `${fmtLat(c[1])}, ${fmtLon(c[0])}`, undefined, false);
    setSearchInput("");
  }
  useEffect(() => {  // keyboard path while drawing: Enter finishes, Backspace removes a point, Escape cancels
    if (!drawing) return;
    const onKey = (ev: KeyboardEvent) => {
      if ((ev.target as HTMLElement).closest("input, textarea, select")) return;
      if (ev.key === "Enter") { ev.preventDefault(); finishDrawing(); }
      else if (ev.key === "Backspace") { ev.preventDefault(); undoDrawPoint(); }
      else if (ev.key === "Escape") cancelDrawing();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawing]); // eslint-disable-line react-hooks/exhaustive-deps

  // Map init
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: MAP_STYLES.satellite,
      center: [78.5, 22.0],
      zoom: 4,
    });
    map.addControl(new maplibregl.ScaleControl(), "bottom-right");
    map.on("style.load", () => {
      map.addSource("selection", { type: "geojson", data: selectionData(areaRef.current) });
      map.addLayer({ id: "sel-fill", type: "fill", source: "selection", paint: { "fill-color": "#F5F0E8", "fill-opacity": 0.12 } });
      map.addLayer({ id: "sel-casing", type: "line", source: "selection", paint: { "line-color": "#0F2A1E", "line-width": 5, "line-opacity": 0.55 } });
      map.addLayer({ id: "sel-outline", type: "line", source: "selection", paint: { "line-color": "#F5F0E8", "line-width": 2.4, "line-dasharray": [6, 3] } });
      map.addSource("footprints", { type: "geojson", data: footprintsRef.current });
      map.addLayer({ id: "footprints", type: "line", source: "footprints", layout: { visibility: showFootprintsRef.current ? "visible" : "none" },
        paint: { "line-color": "#E6B450", "line-width": 2, "line-opacity": 0.95 } }, "sel-fill");
      // Resize handles (rectangle) or vertices (drawn polygon), and the polygon being drawn.
      map.addSource("handles", { type: "geojson", data: handleData(areaRef.current) });
      map.addLayer({ id: "handles", type: "circle", source: "handles", paint: { "circle-radius": 6.5, "circle-color": "#FFFFFF", "circle-stroke-color": "#1A3A2C", "circle-stroke-width": 2 } });
      map.addSource("draft", { type: "geojson", data: draftData(drawingRef.current) });
      map.addLayer({ id: "draft-line", type: "line", source: "draft", filter: ["==", ["geometry-type"], "LineString"], paint: { "line-color": "#E6B450", "line-width": 2.5 } });
      map.addLayer({ id: "draft-points", type: "circle", source: "draft", filter: ["==", ["geometry-type"], "Point"],
        paint: { "circle-radius": ["case", ["get", "first"], 8, 5], "circle-color": ["case", ["get", "first"], "#E6B450", "#FFFFFF"], "circle-stroke-color": "#1A3A2C", "circle-stroke-width": 2 } });
    });
    map.on("click", (e) => {
      if (e.originalEvent.detail > 1 && !drawingRef.current) return;  // the second click of a double-click zoom must not move the area
      const { lng, lat } = e.lngLat;
      const pts = drawingRef.current;
      if (pts) {  // drawing a polygon: each click adds a point; clicking the first point closes the shape
        if (pts.length >= 3) {
          const first = map.project(pts[0]);
          if (Math.hypot(first.x - e.point.x, first.y - e.point.y) < 12) { finishDrawing(); return; }
        }
        addDrawPoint([lng, lat]);
        return;
      }
      selectBbox(areaAround(lng, lat), `${fmtLat(lat)}, ${fmtLon(lng)}`);
      setSearchInput("");
    });
    map.on("mousemove", (e) => {  // the line follows the cursor while drawing
      if (drawingRef.current && drawingRef.current.length > 0)
        (map.getSource("draft") as maplibregl.GeoJSONSource | undefined)?.setData(draftData(drawingRef.current, [e.lngLat.lng, e.lngLat.lat]));
    });
    // Drag inside the shape to move it, a white handle to resize the rectangle or move one polygon
    // point (mouse or one finger). Everything stops at latitude ±85 and longitude ±180 (an area
    // across the 180° meridian is not supported). A resize or move that would make a drawn polygon
    // cross itself is refused on release and the point is put back. On release the shape becomes a
    // user-defined selection labelled by its centre: no longer the searched place.
    // Keyboard and non-drag path: the coordinate editor in the panel.
    type Drag = { kind: "move"; start: maplibregl.LngLat; from: Area } | { kind: "handle"; h: Handle; from: Area } | { kind: "vertex"; i: number; from: Area };
    let drag: Drag | null = null;
    let dragError: string | null = null;
    const startDrag = (e: maplibregl.MapMouseEvent | maplibregl.MapTouchEvent) => {
      const cur = areaRef.current;
      if (drawingRef.current || !cur || ("points" in e && e.points.length !== 1)) return;
      const hit = map.queryRenderedFeatures(e.point, { layers: ["handles"] })[0];
      if (hit) {
        e.preventDefault();
        const props = hit.properties as { h?: Handle; i?: number };
        drag = props.h ? { kind: "handle", h: props.h, from: cur } : { kind: "vertex", i: Number(props.i), from: cur };
      } else if (e.type === "mousedown" || e.type === "touchstart") {
        if (map.queryRenderedFeatures(e.point, { layers: ["sel-fill"] }).length === 0) return;
        e.preventDefault();  // keeps the map from panning during this gesture
        drag = { kind: "move", start: e.lngLat, from: cur };
      }
      dragError = null;
    };
    const moveDrag = (e: maplibregl.MapMouseEvent | maplibregl.MapTouchEvent) => {
      if (!drag) return;
      const { lng, lat } = e.lngLat;
      let next: Area;
      dragError = null;
      if (drag.kind === "move") next = moveArea(drag.from, lng - drag.start.lng, lat - drag.start.lat);
      else if (drag.kind === "handle") next = { bbox: resizeRect(drag.from.bbox, drag.h, lng, lat) };
      else {
        const ring = moveVertex(drag.from.ring ?? [], drag.i, lng, lat);
        dragError = validateRing(ring);
        next = { bbox: boundsOf(ring), ring };
      }
      areaRef.current = next;
      applyMapSelection(map, next);
      setShapeError(dragError);
      labelMarkerRef.current?.setLngLat(centre(next));
    };
    map.on("mouseenter", "sel-fill", () => { if (!drawingRef.current) map.getCanvas().style.cursor = "move"; });
    map.on("mouseleave", "sel-fill", () => { if (!drag) map.getCanvas().style.cursor = ""; });
    map.on("mouseenter", "handles", () => { if (!drawingRef.current) map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "handles", () => { if (!drag) map.getCanvas().style.cursor = ""; });
    map.on("mousedown", startDrag);
    map.on("touchstart", startDrag);
    map.on("mousemove", moveDrag);
    map.on("touchmove", moveDrag);
    const endDrag = () => {
      if (!drag) return;
      const { from } = drag;
      drag = null;
      map.getCanvas().style.cursor = "";
      const a = areaRef.current;
      if (dragError) {  // refused, never repaired: the previous shape is put back
        const why = dragError;
        dragError = null;
        areaRef.current = from;
        applyMapSelection(map, from);
        labelMarkerRef.current?.setLngLat(centre(from));
        setShapeError(`${why} The point was put back.`);
        return;
      }
      if (a && a !== from) { const c = centre(a); selectArea(a, `${fmtLat(c[1])}, ${fmtLon(c[0])}`, undefined, false); }
    };
    map.on("moveend", updateAreaView);
    map.on("mouseup", endDrag);
    map.on("touchend", endDrag);
    map.on("touchcancel", endDrag);
    map.on("load", () => {
      const sel = getPlaceSelection();  // handed over in memory, never via the URL (T31)
      if (sel) {
        selectArea({ bbox: sel.bbox, ring: sel.ring }, sel.label || "Selected area", sel.region, true, sel.origin ?? "user");
        if (sel.label) setSearchInput(sel.label);
      }
    });
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, [selectBbox, selectArea]);

  // Layer switching
  function switchLayer(layer: MapLayerKey) {
    setMapLayer(layer);
    const map = mapRef.current;
    if (!map) return;
    // diff: false forces a full reload, so "style.load" fires and re-adds the selection overlay.
    map.setStyle(MAP_STYLES[layer], { diff: false });
  }

  // Turning the footprints on frames them with the area: scene tiles are about 110 km wide, so at the
  // area's zoom their edges are off screen and the toggle would look like it did nothing.
  function toggleFootprints(on: boolean) {
    setShowFootprints(on);
    const map = mapRef.current;
    const feats = footprintsRef.current.features;
    if (!on || !map || feats.length === 0) return;
    let w = Infinity, s = Infinity, e = -Infinity, n = -Infinity;
    const visit = (c: unknown): void => {
      if (Array.isArray(c) && typeof c[0] === "number") { w = Math.min(w, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1] as number); n = Math.max(n, c[1] as number); }
      else if (Array.isArray(c)) c.forEach(visit);
    };
    feats.forEach((f) => visit((f.geometry as { coordinates?: unknown }).coordinates));
    const b = areaRef.current?.bbox;
    if (b) { w = Math.min(w, b.w); e = Math.max(e, b.e); s = Math.min(s, b.s); n = Math.max(n, b.n); }
    if (Number.isFinite(w)) map.fitBounds([[w, s], [e, n]], { padding: 50, duration: 700 });
  }

  // Footprints layer follows the current discovery answer and the Layers toggle.
  useEffect(() => {
    footprintsRef.current = { type: "FeatureCollection", features: (discovery.data?.items ?? [])
      .filter((i) => i.footprint).map((i) => ({ type: "Feature", geometry: i.footprint as unknown as GeoJSON.Geometry, properties: {} })) };
    showFootprintsRef.current = showFootprints;
    const map = mapRef.current;
    (map?.getSource("footprints") as maplibregl.GeoJSONSource | undefined)?.setData(footprintsRef.current);
    if (map?.getLayer("footprints")) map.setLayoutProperty("footprints", "visibility", showFootprints ? "visible" : "none");
  }, [discovery.data, showFootprints]);

  // Screen 02 → 03: explicit confirmation carries the area, its origin and the window, in memory only.
  function confirmArea() {
    if (!bbox || !windowOk) return;
    setPlaceSelection({ bbox, ring: area?.ring, label: placeLabel || "Selected area", region: placeRegion, origin, window: win });
    navigate("/explore/place");
  }
  const originNote = origin === "place" ? "Default area around the centre of the searched place, not its boundary" : area?.ring ? "Drawn polygon" : "User-defined area";

  // Computed
  const latestAcq = discovery.data?.items?.[0]?.acquired_at;
  const totalReturned = discovery.data?.total_returned ?? 0;
  const isTruncated = discovery.data?.truncated ?? false;  // server-judged: the total may be unknown
  // T03: count acquisitions, not products; unknown identity is counted apart, never deduplicated
  const acqCount = (discovery.data?.distinct_acquisitions ?? 0) + (discovery.data?.unknown_identity ?? 0);
  const sceneLabel = isTruncated ? `${totalReturned}+ products (more not fetched)`
    : `${discovery.data?.distinct_acquisitions ?? 0} acquisition${discovery.data?.distinct_acquisitions === 1 ? "" : "s"}`
      + (totalReturned !== discovery.data?.distinct_acquisitions ? ` · ${totalReturned} products` : "")
      + (discovery.data?.unknown_identity ? ` · ${discovery.data.unknown_identity} of unknown identity` : "");

  const PANEL_INPUT: React.CSSProperties = {
    width: "100%", padding: "12px 14px 12px 38px",
    fontSize: 14, borderRadius: 12, fontFamily: "inherit",
    border: "none", background: "#fff", color: "#1A3A2C",
    outline: "none", boxSizing: "border-box",
    boxShadow: "0 1px 6px rgba(26,58,44,0.10)",
    height: 48,
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: narrow ? "auto" : "100vh", minHeight: "100vh", overflow: narrow ? "visible" : "hidden", fontFamily: "inherit", background: "#1A3A2C" }}>
      {/* Main row: sidebar + content (cream panel + map). Phone width: panel above the map, no sidebar. */}
      <div style={{ display: "flex", flex: 1, overflow: narrow ? "visible" : "hidden", minHeight: 0 }}>

        {/* Narrow sidebar */}
        {!narrow && <NarrowSidebar activePath="/map" />}

        {/* Content area — padded inside the dark shell */}
        <div style={{ flex: 1, display: "flex", flexDirection: narrow ? "column" : "row", gap: 12, padding: narrow ? 8 : "16px 16px 0", overflow: narrow ? "visible" : "hidden", minWidth: 0 }}>

        {/* Search panel */}
        <div style={{
          width: narrow ? "auto" : 320, flexShrink: 0, background: "#F3EFE6", display: "flex", flexDirection: "column",
          borderRadius: 16, overflow: narrow ? "visible" : "auto", paddingBottom: 16,
        }}>
          {/* Back link */}
          <div style={{ padding: "14px 20px 0" }}>
            <Link to="/" style={{ fontSize: 11, color: "#7A9E82", textDecoration: "none", display: "inline-flex", alignItems: "center", gap: 4 }}>
              <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.5}><path d="M8 2L4 6l4 4" /></svg>
              Back to home
            </Link>
          </div>

          {/* Heading */}
          <div style={{ padding: "12px 20px 10px" }}>
            <h1 style={{
              margin: 0, fontFamily: "'Playfair Display', Georgia, serif",
              fontSize: 26, fontWeight: 700, color: "#1A3A2C", lineHeight: 1.25, letterSpacing: "-0.01em",
            }}>
              Where would you<br />like to explore?
            </h1>
          </div>

          {/* Search input */}
          <div style={{ padding: "0 20px", position: "relative" }}>
            <div style={{ position: "relative" }}>
              <svg width={16} height={16} viewBox="0 0 16 16" fill="none" stroke="#7A9E82" strokeWidth={1.5} style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", pointerEvents: "none" }}>
                <circle cx={7} cy={7} r={4.5} />
                <line x1={10.5} y1={10.5} x2={14} y2={14} />
              </svg>
              <input
                type="text"
                value={searchInput}
                onChange={e => { setSearchInput(e.target.value); if (panelMode === "results") setPanelMode("idle"); }}
                onKeyDown={handleKeyDown}
                placeholder="Search a city, lake, forest or river…"
                style={PANEL_INPUT}
                aria-label="Place search"
                aria-autocomplete="list"
                aria-expanded={panelMode === "results"}
              />
              {searchInput && (
                <button
                  onClick={() => { setSearchInput(""); setPanelMode("idle"); setSearchResults([]); }}
                  style={{ position: "absolute", right: 10, top: "50%", transform: "translateY(-50%)", background: "none", border: "none", cursor: "pointer", color: "#7A9E82", padding: 2, lineHeight: 1 }}
                  aria-label="Clear search"
                >×</button>
              )}
            </div>
            {searchError && <p style={{ margin: "4px 0 0", fontSize: 11, color: "#9B4E2F" }}>{searchError}</p>}
            {searchNote && <p role="status" style={{ margin: "4px 0 0", fontSize: 11, color: "#4A6B55" }}>{searchNote}</p>}
            {searchLoading && (
              <div style={{ marginTop: 6, display: "flex", alignItems: "center", gap: 6 }}>
                <Spinner label="" />
                <span style={{ fontSize: 12, color: "#7A9E82" }}>Searching…</span>
              </div>
            )}
          </div>

          {/* Results list */}
          {panelMode === "results" && searchResults.length > 0 && (
            <ul role="listbox" style={{ listStyle: "none", margin: "8px 20px 0", padding: 0, background: "#FDFAF5", borderRadius: 8, border: "1px solid #C8D8C8", overflow: "hidden" }}>
              {searchResults.map((r, i) => {
                const parts = r.display_name.split(",");
                return (
                  <li key={`${r.osm_type}${r.osm_id}`} role="option" aria-selected={focused === i}>
                    <button
                      onClick={() => pickResult(r)}
                      onMouseEnter={() => setFocused(i)}
                      style={{
                        width: "100%", textAlign: "left", padding: "9px 14px",
                        background: focused === i ? "#EDE7DA" : "transparent",
                        border: "none", borderBottom: "1px solid #EDE7DA",
                        cursor: "pointer", display: "flex", alignItems: "center", gap: 10, fontFamily: "inherit",
                      }}
                    >
                      <svg width={12} height={14} viewBox="0 0 12 14" fill="#B8762A" style={{ flexShrink: 0 }}>
                        <path d="M6 0C3.24 0 1 2.24 1 5c0 3.75 5 9 5 9s5-5.25 5-9c0-2.76-2.24-5-5-5zm0 7a2 2 0 1 1 0-4 2 2 0 0 1 0 4z" />
                      </svg>
                      <span>
                        <span style={{ fontSize: 13, fontWeight: 600, color: "#1A3A2C", display: "block" }}>{parts[0]}</span>
                        {parts.length > 1 && <span style={{ fontSize: 11, color: "#7A9E82" }}>{parts.slice(1, 3).join(",").trim()}</span>}
                      </span>
                      <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="#C8D8C8" strokeWidth={1.5} style={{ marginLeft: "auto", flexShrink: 0 }}>
                        <line x1={3} y1={7} x2={11} y2={7} />
                        <path d="M7 3l4 4-4 4" />
                      </svg>
                    </button>
                  </li>
                );
              })}
              <li role="presentation" style={{ fontSize: 10, color: "#4A6B55", padding: "4px 12px", listStyle: "none" }}>{OSM_ATTRIBUTION}</li>
            </ul>
          )}

          {/* Search CTA button when idle */}
          {panelMode !== "results" && searchInput.trim() && (
            <div style={{ padding: "8px 20px 0" }}>
              <button
                onClick={doSearch}
                disabled={searchLoading}
                style={{ width: "100%", padding: "9px 14px", borderRadius: 8, background: "#1A3A2C", color: "#F5F0E8", border: "none", cursor: "pointer", fontSize: 13, fontWeight: 600 }}
              >
                {searchLoading ? "Searching…" : "Search"}
              </button>
            </div>
          )}

          {/* Or choose on the map — with top divider */}
          <div style={{ margin: "10px 20px 0", borderTop: "1px solid rgba(0,0,0,0.09)" }} />
          <div style={{ padding: "12px 20px 0" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
              <span style={{ fontSize: 12, fontStyle: "italic", color: "#4A6B55" }}>Or choose on the map</span>
              {/* map-grid + pin composite icon */}
              <svg width={22} height={22} viewBox="0 0 22 22" fill="none" strokeLinecap="round" strokeLinejoin="round">
                <rect x={2} y={2} width={8} height={8} rx={1.5} stroke="#9AB8A0" strokeWidth={1.1} opacity={0.7} />
                <rect x={12} y={2} width={8} height={8} rx={1.5} stroke="#9AB8A0" strokeWidth={1.1} opacity={0.7} />
                <rect x={2} y={12} width={8} height={8} rx={1.5} stroke="#9AB8A0" strokeWidth={1.1} opacity={0.7} />
                <path d="M16 12.5C14.62 12.5 13.5 13.62 13.5 15c0 2.1 2.5 4.5 2.5 4.5s2.5-2.4 2.5-4.5c0-1.38-1.12-2.5-2.5-2.5z" fill="#B8762A" stroke="none" />
                <circle cx={16} cy={15} r={1} fill="#F5F0E8" stroke="none" />
              </svg>
            </div>
            {bbox ? (
              /* Preview card — EAE4D7 tinted container, image top, title+↗ below */
              <div style={{ borderRadius: 12, background: "rgba(234,228,215,0.75)", padding: 10 }}>
                <div style={{ height: 100, borderRadius: 8, overflow: "hidden", marginBottom: 10 }}>
                  <ImageUnavailable label="No verified imagery for this area yet" style={{ width: "100%", height: "100%" }} />
                </div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
                  <div>
                    <div style={{ fontFamily: "'Playfair Display', Georgia, serif", fontSize: 16, fontWeight: 700, color: "#1A3A2C", lineHeight: 1.2 }}>{placeLabel}</div>
                    {placeRegion && <div style={{ fontSize: 10, color: "#4A6B55", marginTop: 1 }}>{placeRegion}</div>}
                    <div data-testid="area-origin" style={{ fontSize: 10, color: "#7A9E82", marginTop: 2 }}>{originNote} · {areaLabel(area!)}</div>
                  </div>
                  <button
                    onClick={confirmArea}
                    disabled={!windowOk}
                    style={{ width: 32, height: 32, borderRadius: "50%", background: "#1A3A2C", border: "none", cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center", color: "#F5F0E8", flexShrink: 0 }}
                    aria-label="Explore this area"
                  >
                    <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round"><line x1={3} y1={11} x2={11} y2={3} /><path d="M5 3h6v6" /></svg>
                  </button>
                </div>
              </div>
            ) : (
              <p style={{ margin: 0, fontSize: 11, color: "#4A6B55", fontStyle: "italic" }}>
                Click anywhere on the map to select an area, or enter coordinates below.
              </p>
            )}
            <AreaEditor bbox={bbox} isPolygon={!!area?.ring} onApply={(b) => { selectBbox(b, `${fmtLat((b.s + b.n) / 2)}, ${fmtLon((b.w + b.e) / 2)}`); setSearchInput(""); }} />
            <fieldset style={{ border: "none", padding: 0, margin: "12px 0 0" }}>
              <legend style={{ fontSize: 12, fontWeight: 600, color: "#1A3A2C", padding: 0 }}>Observation period</legend>
              <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
                {([["From", winStart, setWinStart], ["To", winEnd, setWinEnd]] as const).map(([l, val, set]) => (
                  <label key={l} style={{ flex: 1, display: "flex", flexDirection: "column", fontSize: 10, color: "#4A6B55", gap: 2 }}>{l}
                    <input type="date" value={val} onChange={(e) => set(e.target.value)} aria-invalid={!windowOk}
                      style={{ padding: "5px 6px", fontSize: 12, border: "1px solid #C8D8C8", borderRadius: 6, background: "#fff", color: "#1A3A2C", fontFamily: "inherit" }} />
                  </label>
                ))}
              </div>
              {!windowOk && <p role="alert" style={{ margin: "4px 0 0", fontSize: 11, color: "#9B4E2F" }}>{win as string}</p>}
            </fieldset>
          </div>

          {/* Spacer pushes content up */}
          <div style={{ flex: 1 }} />
        </div>

        {/* Map area */}
        <div style={{ flex: narrow ? "none" : 1, height: narrow ? "75vh" : undefined, position: "relative", overflow: "hidden", borderRadius: narrow ? 16 : "16px 16px 0 0" }}>
          {/* Map container */}
          <div ref={containerRef} style={{ position: "absolute", inset: 0 }} aria-label="Planetary exploration map" />

          {/* ── Top-right controls ── */}
          <div style={{ position: "absolute", top: 12, right: 12, zIndex: 11, display: "flex", alignItems: "center", gap: 8 }}>
            {/* Layer pill switcher */}
            <div style={{ display: "flex", background: "rgba(245,240,232,0.97)", borderRadius: 10, padding: 3, gap: 2, border: "1px solid rgba(200,216,200,0.6)", boxShadow: "0 2px 8px rgba(26,58,44,0.14)" }}>
              {([
                { key: "satellite", label: "Satellite", icon: <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth={1.3} strokeLinecap="round"><circle cx={6.5} cy={6.5} r={5.5} /><ellipse cx={6.5} cy={6.5} rx={2.5} ry={5.5} /><line x1={1} y1={6.5} x2={12} y2={6.5} /></svg> },
                { key: "terrain",   label: "Terrain",   icon: <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth={1.3} strokeLinecap="round" strokeLinejoin="round"><path d="M1 11l4-7 3 4 2-3 3 6" /></svg> },
                { key: "map",       label: "Map",       icon: <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth={1.3} strokeLinecap="round"><path d="M1 3l4-1.5 3 1.5 4-1.5v9l-4 1.5-3-1.5-4 1.5V3z" /><line x1={5} y1={1.5} x2={5} y2={10} /><line x1={8} y1={3} x2={8} y2={11.5} /></svg> },
              ] as { key: MapLayerKey; label: string; icon: React.ReactNode }[]).map(({ key, label, icon }) => (
                <button key={key} onClick={() => switchLayer(key)} style={{
                  display: "flex", alignItems: "center", gap: 5,
                  padding: "5px 11px", borderRadius: 7, border: "none", cursor: "pointer",
                  fontSize: 11, fontWeight: mapLayer === key ? 700 : 400, fontFamily: "inherit",
                  background: mapLayer === key ? "#1A3A2C" : "transparent",
                  color: mapLayer === key ? "#F5F0E8" : "#4A6B55", transition: "all 0.15s",
                }}>
                  {icon}{label}
                </button>
              ))}
            </div>
            {/* Draw polygon: click points, close the shape, then drag the white points to reshape it */}
            <button type="button" aria-pressed={drawing !== null} onClick={() => (drawing ? cancelDrawing() : startDrawing())}
              style={{ display: "flex", alignItems: "center", gap: 5, background: drawing ? "#1A3A2C" : "rgba(245,240,232,0.97)", color: drawing ? "#F5F0E8" : "#1A3A2C", border: "1px solid rgba(200,216,200,0.6)", borderRadius: 10, padding: "6px 12px", fontSize: 11, fontWeight: 500, cursor: "pointer", boxShadow: "0 2px 8px rgba(26,58,44,0.14)", fontFamily: "inherit" }}>
              <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="currentColor" strokeWidth={1.3} strokeLinejoin="round"><path d="M2 10.5 3.5 3 9 1.5l2 5.5-4 4z" /></svg>
              {drawing ? "Cancel drawing" : "Draw polygon"}
            </button>
            {/* Layers dropdown button */}
            <div style={{ position: "relative" }}>
            <button aria-expanded={layersOpen} aria-controls="layers-menu" onClick={() => setLayersOpen((o) => !o)} style={{ display: "flex", alignItems: "center", gap: 5, background: "rgba(245,240,232,0.97)", border: "1px solid rgba(200,216,200,0.6)", borderRadius: 10, padding: "6px 12px", fontSize: 11, fontWeight: 500, color: "#1A3A2C", cursor: "pointer", boxShadow: "0 2px 8px rgba(26,58,44,0.14)" }}>
              <svg width={13} height={13} viewBox="0 0 13 13" fill="none" stroke="#4A6B55" strokeWidth={1.3} strokeLinecap="round"><path d="M1 3l5.5 2.5L12 3M1 6.5l5.5 2.5L12 6.5M1 10l5.5 2.5L12 10" /></svg>
              Layers
              <svg width={9} height={9} viewBox="0 0 9 9" fill="none" stroke="#4A6B55" strokeWidth={1.4} strokeLinecap="round"><path d="M2 3.5l2.5 2.5L7 3.5" /></svg>
            </button>
            {layersOpen && (
              <div id="layers-menu" style={{ position: "absolute", right: 0, top: 36, width: 230, background: "rgba(245,240,232,0.98)", border: "1px solid #C8D8C8", borderRadius: 10, padding: 10, fontSize: 11, color: "#1A3A2C", boxShadow: "0 4px 16px rgba(26,58,44,0.18)" }}>
                <label style={{ display: "flex", gap: 6, alignItems: "flex-start" }}>
                  <input type="checkbox" checked={showFootprints} onChange={(e) => toggleFootprints(e.target.checked)} />
                  <span>Scene footprints<br /><span style={{ color: "#4A6B55" }}>Catalogue footprints of the scenes found for this area and period ({discovery.data?.items.length ?? 0}). Where a scene was acquired, not where it is usable.</span></span>
                </label>
                {showFootprints && (
                  <p role="status" style={{ margin: "6px 0 0", color: "#4A6B55" }}>
                    {(discovery.data?.items.length ?? 0) === 0
                      ? "No scene was found for this area and period, so there is nothing to draw. Widen the period."
                      : "Each outline is one whole scene (about 110 km across); the map zoomed out to show them with your area."}
                  </p>
                )}
              </div>
            )}
            </div>
          </div>

          {areaView !== "visible" && bbox && (
            <div role="status" style={{ position: "absolute", left: "50%", top: 64, transform: "translateX(-50%)", zIndex: 11, display: "flex", gap: 10, alignItems: "center",
              background: "rgba(245,240,232,0.97)", border: "1px solid #C8D8C8", borderRadius: 10, padding: "6px 12px", fontSize: 12, color: "#1A3A2C", boxShadow: "0 2px 8px rgba(26,58,44,0.2)" }}>
              <span>{areaView === "inside" ? "You are zoomed inside your selected area." : "Your selected area is out of view."}</span>
              <button type="button" onClick={showArea} style={{ padding: "4px 10px", fontSize: 12, fontWeight: 600, borderRadius: 6, border: "1px solid #1A3A2C", background: "#1A3A2C", color: "#F5F0E8", cursor: "pointer", fontFamily: "inherit" }}>Show the area</button>
            </div>
          )}

          {drawing && (
            <div role="group" aria-label="Draw polygon" style={{ position: "absolute", left: "50%", bottom: narrow ? 70 : 24, transform: "translateX(-50%)", zIndex: 12, maxWidth: "min(92%, 520px)", background: "rgba(245,240,232,0.98)", border: "1px solid #C8D8C8", borderRadius: 12, padding: "10px 14px", fontSize: 12, color: "#1A3A2C", boxShadow: "0 4px 16px rgba(26,58,44,0.25)" }}>
              <div style={{ marginBottom: 6 }}>
                {drawing.length === 0 ? "Click on the map to place the first corner of your area."
                  : drawing.length < 3 ? `${drawing.length} point${drawing.length === 1 ? "" : "s"} placed. Place at least 3 points.`
                  : `${drawing.length} points placed. Click the gold first point, or press Finish, to close the shape.`}
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                <button type="button" onClick={finishDrawing} disabled={drawing.length < 3} style={{ padding: "5px 12px", fontSize: 12, fontWeight: 600, borderRadius: 6, border: "1px solid #1A3A2C", background: drawing.length < 3 ? "#9CB3A4" : "#1A3A2C", color: "#F5F0E8", cursor: drawing.length < 3 ? "not-allowed" : "pointer", fontFamily: "inherit" }}>Finish shape</button>
                <button type="button" onClick={undoDrawPoint} disabled={drawing.length === 0} style={{ padding: "5px 12px", fontSize: 12, borderRadius: 6, border: "1px solid #C8D8C8", background: "#FFFDF8", color: "#1A3A2C", cursor: drawing.length === 0 ? "not-allowed" : "pointer", fontFamily: "inherit" }}>Undo point</button>
                <button type="button" onClick={cancelDrawing} style={{ padding: "5px 12px", fontSize: 12, borderRadius: 6, border: "1px solid #C8D8C8", background: "#FFFDF8", color: "#1A3A2C", cursor: "pointer", fontFamily: "inherit" }}>Cancel</button>
              </div>
            </div>
          )}
          {shapeError && (
            <div role="alert" style={{ position: "absolute", left: "50%", top: 100, transform: "translateX(-50%)", zIndex: 13, maxWidth: "min(92%, 460px)", background: "#FBEDE6", border: "1px solid #D9A88F", borderRadius: 10, padding: "8px 12px", fontSize: 12, color: "#7A3A1F", boxShadow: "0 2px 8px rgba(26,58,44,0.2)" }}>
              {shapeError}
            </div>
          )}

          {/* ── Custom zoom + locate stack ── */}
          <div style={{ position: "absolute", top: 60, right: 12, zIndex: 10, display: "flex", flexDirection: "column", gap: 2 }}>
            {[
              { label: "+", title: "Zoom in", onClick: () => mapRef.current?.zoomIn(), content: <span style={{ fontSize: 18, lineHeight: 1, fontWeight: 300 }}>+</span> },
              { label: "−", title: "Zoom out", onClick: () => mapRef.current?.zoomOut(), content: <span style={{ fontSize: 18, lineHeight: 1, fontWeight: 300 }}>−</span> },
              { label: "⌖", title: "Locate me", onClick: () => { navigator.geolocation?.getCurrentPosition(p => { mapRef.current?.flyTo({ center: [p.coords.longitude, p.coords.latitude], zoom: 10 }); }); }, content: <svg width={15} height={15} viewBox="0 0 15 15" fill="none" stroke="currentColor" strokeWidth={1.4} strokeLinecap="round"><circle cx={7.5} cy={7.5} r={3} /><line x1={7.5} y1={1} x2={7.5} y2={4} /><line x1={7.5} y1={11} x2={7.5} y2={14} /><line x1={1} y1={7.5} x2={4} y2={7.5} /><line x1={11} y1={7.5} x2={14} y2={7.5} /></svg> },
            ].map(btn => (
              <button key={btn.label} onClick={btn.onClick} title={btn.title} style={{
                width: 32, height: 32, background: "rgba(245,240,232,0.97)", border: "1px solid rgba(200,216,200,0.6)",
                borderRadius: 7, cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center",
                color: "#1A3A2C", boxShadow: "0 2px 6px rgba(26,58,44,0.12)",
              }}>{btn.content}</button>
            ))}
          </div>

          {/* ── Bottom-left: selected place summary card ── */}
          {bbox && (
            <div style={{
              position: "absolute", bottom: narrow ? 72 : 20, left: narrow ? 8 : 20, right: narrow ? 8 : undefined, zIndex: 10,
              background: "rgba(245,240,232,0.97)", borderRadius: 14,
              border: "1px solid #C8D8C8", padding: "14px 16px", width: narrow ? "auto" : 360,
              boxShadow: "0 4px 24px rgba(26,58,44,0.18)",
            }}>
              {/* Header row */}
              <div style={{ display: "flex", gap: 12, alignItems: "flex-start" }}>
                <ImageUnavailable label="No preview" style={{ width: 70, height: 70, borderRadius: 8, flexShrink: 0 }} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontFamily: "'Playfair Display', Georgia, serif", fontSize: 17, fontWeight: 700, color: "#1A3A2C", lineHeight: 1.2 }}>{placeLabel}</div>
                  {placeRegion && <div style={{ fontSize: 11, color: "#7A9E82", marginTop: 2 }}>{placeRegion}</div>}
                  <div style={{ display: "flex", gap: 12, fontSize: 11, color: "#4A6B55", marginTop: 5, flexWrap: "wrap" }}>
                    <span style={{ display: "flex", alignItems: "center", gap: 3 }}>
                      <svg width={11} height={11} viewBox="0 0 11 11" fill="none" stroke="currentColor" strokeWidth={1.2}><rect x={1} y={1} width={9} height={9} rx={1} /></svg>
                      {areaLabel(area!)}
                    </span>
                    {latestAcq && (
                      <span style={{ display: "flex", alignItems: "center", gap: 3 }}>
                        <svg width={11} height={11} viewBox="0 0 11 11" fill="none" stroke="currentColor" strokeWidth={1.2}><rect x={1} y={2} width={9} height={8} rx={1} /><line x1={4} y1={1} x2={4} y2={3} /><line x1={7} y1={1} x2={7} y2={3} /><line x1={1} y1={5} x2={10} y2={5} /></svg>
                        Latest: {relativeDate(latestAcq)}
                      </span>
                    )}
                  </div>
                </div>
                <button onClick={() => setPanelMode("idle")} style={{ background: "none", border: "none", color: "#B8C8B8", cursor: "pointer", fontSize: 16, lineHeight: 1, padding: "2px 4px", flexShrink: 0 }} aria-label="Collapse">∧</button>
              </div>
              {/* Source icons row */}
              <div style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid #D4E4D0", display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontSize: 11, color: "#4A6B55" }}>
                  <strong style={{ color: "#1A3A2C" }}>Sentinel-2 L2A</strong> (Earth Search):{" "}
                  {!windowOk ? "set a valid period" : totalReturned > 0 && acqCount > 0 ? sceneLabel : discovery.isFetching ? "Searching…" : discovery.isError ? "discovery unavailable (not the same as no scenes)" : discovery.data ? "no scenes returned for this period" : "—"}
                  <br /><span style={{ color: "#7A9E82" }}>Radar and Landsat are searched on the next screen. Weather and ground sources are not connected.</span>
                </span>
              </div>
              {aoiCheck.data && ndviCheck && (
                <div data-testid="aoi-scale" style={{ marginTop: 6, fontSize: 11, color: "#4A6B55" }}>
                  {aoiCheck.data.area_km2.toLocaleString(undefined, { maximumFractionDigits: 1 })} km² ·{" "}
                  {ndviCheck.eligible
                    ? "small enough for NDVI analysis"
                    : `discovery only: NDVI analysis needs an area of at most ${ndviCheck.max_km2} km²`}
                  {!ndviCheck.eligible && bbox && (
                    <button
                      type="button"
                      onClick={() => selectBbox(analysisSquare(bbox, ndviCheck.max_km2), placeLabel || "Selected area", placeRegion)}
                      style={{ display: "block", marginTop: 6, padding: "5px 10px", fontSize: 11, fontWeight: 600, borderRadius: 6, border: "1px solid #C8D8C8", background: "#FFFDF8", color: "#1A3A2C", cursor: "pointer", fontFamily: "inherit" }}
                    >
                      Use an analysis-sized area at the centre
                    </button>
                  )}
                </div>
              )}
            </div>
          )}

          {/* ── Bottom-right: draw/adjust card + explore CTA ── */}
          {(!drawCardDismissed || bbox) && (
            <div style={{ position: "absolute", bottom: narrow ? 12 : 20, right: narrow ? 8 : 20, left: narrow ? 8 : undefined, zIndex: 10, width: narrow ? "auto" : 210, display: "flex", flexDirection: "column", gap: 8 }}>
              {!drawCardDismissed && !narrow && (
                <div style={{ background: "rgba(245,240,232,0.97)", borderRadius: 14, border: "1px solid #C8D8C8", padding: "14px 16px", boxShadow: "0 4px 24px rgba(26,58,44,0.18)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                    <span style={{ fontSize: 12, fontWeight: 700, color: "#1A3A2C", display: "flex", alignItems: "center", gap: 5 }}>
                      <span style={{ color: "#B8762A" }}>✦</span> Draw or adjust
                    </span>
                    <button onClick={() => setDrawCardDismissed(true)} style={{ background: "none", border: "none", color: "#B8C8B8", cursor: "pointer", fontSize: 16, lineHeight: 1, padding: "0 2px" }}>×</button>
                  </div>
                  <p style={{ margin: "0 0 10px", fontSize: 11, color: "#4A6B55", lineHeight: 1.5 }}>Drag inside the shape to move it, or drag the white handles to resize it. Use Draw polygon (top right) to outline your own shape.</p>
                  <svg width="100%" height={52} viewBox="0 0 170 52" fill="none" style={{ display: "block" }}>
                    <polygon points="20,42 45,10 95,16 140,42 80,46" fill="none" stroke="#C8D8C8" strokeWidth={1.5} strokeDasharray="5 3" />
                    {[[20,42],[45,10],[95,16],[140,42],[80,46]].map(([x,y], i) => (
                      <circle key={i} cx={x} cy={y} r={3.5} fill="#F5F0E8" stroke="#B8C8B8" strokeWidth={1} />
                    ))}
                  </svg>
                </div>
              )}
              {/* Explore CTA — only once a place is selected */}
              {bbox && (
                <button
                  onClick={confirmArea}
                  disabled={!windowOk}
                  style={{ width: "100%", padding: "12px 16px", borderRadius: 12, background: "rgba(245,240,232,0.97)", color: "#1A3A2C", border: "1px solid #C8D8C8", cursor: "pointer", fontSize: 13, fontWeight: 600, display: "flex", alignItems: "center", justifyContent: "space-between", boxShadow: "0 4px 16px rgba(26,58,44,0.14)" }}
                >
                  Explore this area
                  <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"><line x1={3} y1={7} x2={11} y2={7} /><path d="M7 3l4 4-4 4" /></svg>
                </button>
              )}
            </div>
          )}
        </div> {/* end map area */}
        </div> {/* end content area */}
      </div> {/* end main row */}

      {/* Footer bar */}
      <footer style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "18px 16px", flexShrink: 0, position: "relative", overflow: "hidden" }}>
        {/* Topographic contour waves — faint organic lines */}
        <svg style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }} preserveAspectRatio="none" viewBox="0 0 1200 56" fill="none">
          <path d="M0 38 Q150 28 300 36 T600 32 T900 38 T1200 30" stroke="rgba(234,228,215,0.07)" strokeWidth={1} fill="none" />
          <path d="M0 44 Q200 34 400 42 T800 38 T1200 44" stroke="rgba(234,228,215,0.05)" strokeWidth={1} fill="none" />
          <path d="M0 30 Q100 22 250 28 T550 24 T850 30 T1200 22" stroke="rgba(234,228,215,0.04)" strokeWidth={1} fill="none" />
          <path d="M0 50 Q300 42 500 48 T900 44 T1200 50" stroke="rgba(234,228,215,0.04)" strokeWidth={1} fill="none" />
        </svg>
        {/* Left: aligns with cream drawer left edge (sidebar 112 + content padding 16 = 128; footer padding 16 → marginLeft 112) */}
        <span style={{ marginLeft: 112, fontSize: 11.5, letterSpacing: "0.22em", textTransform: "uppercase", color: "#EAE4D7", fontWeight: 500, position: "relative" }}>
          Observe · Compare · Contribute
        </span>
        {/* Right: aligns with map right edge (content padding 16 → marginRight 0) */}
        <div style={{ display: "flex", alignItems: "center", gap: 7, position: "relative" }}>
          <svg width={15} height={15} viewBox="0 0 15 15" fill="none" stroke="#EAE4D7" strokeWidth={1.2} strokeLinecap="round" opacity={0.8}>
            <circle cx={7.5} cy={7.5} r={6.5} />
            <ellipse cx={7.5} cy={7.5} rx={3} ry={6.5} />
            <line x1={1} y1={7.5} x2={14} y2={7.5} />
          </svg>
          <span style={{ fontFamily: "'Playfair Display', Georgia, serif", fontStyle: "italic", fontSize: 13, color: "#EAE4D7" }}>
            A shared observatory for our changing planet.
          </span>
        </div>
      </footer>
    </div>
  );
}
