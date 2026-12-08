import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { OSM_ATTRIBUTION, searchPlaces, type PlaceResult } from "../api/places";

export interface AoiSelection {
  name: string;
  geojson: GeoJSON.Polygon;
  bbox: [number, number, number, number]; // [west, south, east, north]
}

type NominatimResult = PlaceResult;

function bboxToPolygon(bbox: [number, number, number, number]): GeoJSON.Polygon {
  const [west, south, east, north] = bbox;
  return {
    type: "Polygon",
    coordinates: [[
      [west, south], [east, south], [east, north], [west, north], [west, south],
    ]],
  };
}

function bboxFromNominatim(r: NominatimResult): [number, number, number, number] {
  const [south, north, west, east] = r.boundingbox.map(Number) as [number, number, number, number];
  return [west, south, east, north];
}

function PreviewMap({ selection }: { selection: AoiSelection | null }) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  useEffect(() => {
    if (!ref.current || mapRef.current) return;
    const map = new maplibregl.Map({
      container: ref.current,
      style: {
        version: 8,
        sources: { "osm": { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap" } },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
      center: [0, 20],
      zoom: 1,
      interactive: true,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    mapRef.current = map;
    return () => { map.remove(); mapRef.current = null; };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selection) return;

    function update() {
      if (!map) return;
      const geojsonData: GeoJSON.Feature = { type: "Feature", geometry: selection!.geojson, properties: {} };
      if (map.getSource("aoi")) {
        (map.getSource("aoi") as maplibregl.GeoJSONSource).setData(geojsonData);
      } else {
        map.addSource("aoi", { type: "geojson", data: geojsonData });
        map.addLayer({ id: "aoi-fill", type: "fill", source: "aoi", paint: { "fill-color": "#1D4ED8", "fill-opacity": 0.12 } });
        map.addLayer({ id: "aoi-line", type: "line", source: "aoi", paint: { "line-color": "#1D4ED8", "line-width": 2, "line-dasharray": [4, 2] } });
      }
      const [west, south, east, north] = selection!.bbox;
      map.fitBounds([[west, south], [east, north]], { padding: 40, animate: true, maxZoom: 14 });
    }

    if (map.isStyleLoaded()) update();
    else map.once("load", update);
  }, [selection]);

  return <div ref={ref} style={{ height: 220, borderRadius: 6, border: "1px solid var(--border)", overflow: "hidden" }} />;
}

function expandBbox(
  base: [number, number, number, number],
  pct: number,
): [number, number, number, number] {
  const [west, south, east, north] = base;
  const dLon = ((east - west) * pct) / 100 / 2;
  const dLat = ((north - south) * pct) / 100 / 2;
  return [
    Math.max(-180, west - dLon),
    Math.max(-90,  south - dLat),
    Math.min(180,  east + dLon),
    Math.min(90,   north + dLat),
  ];
}

export function AoiPicker({
  value,
  onChange,
}: {
  value: AoiSelection | null;
  onChange: (sel: AoiSelection | null) => void;
}) {
  const [query, setQuery] = useState(value?.name ?? "");
  const [results, setResults] = useState<NominatimResult[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [expandPct, setExpandPct] = useState(0);
  const baseBbox = useRef<[number, number, number, number] | null>(null);
  const inflight = useRef<AbortController | null>(null);  // the in-flight search, cancelled by the next
  const [searchError, setSearchError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  function handleQueryChange(v: string) {
    setQuery(v);  // explicit submit only (A04): typing sends nothing
    if (v.length < 3) { setResults([]); setOpen(false); }
  }

  async function runSearch() {
    if (query.trim().length < 3) return;
    inflight.current?.abort();
    const ctrl = new AbortController();
    inflight.current = ctrl;
    setLoading(true);
    setSearchError(null);
    try {
      const data = (await searchPlaces(query.trim(), ctrl.signal)).results;
      if (inflight.current !== ctrl) return;  // a newer search superseded this one
      setResults(data);
      setOpen(data.length > 0);
      if (data.length === 0) setSearchError("No places found. Try another name.");
    } catch (e) {
      if (!ctrl.signal.aborted) setSearchError(e instanceof Error ? e.message : "Search unavailable.");
    } finally {
      if (inflight.current === ctrl) setLoading(false);
    }
  }

  function selectResult(r: NominatimResult) {
    const bbox = bboxFromNominatim(r);
    baseBbox.current = bbox;
    setExpandPct(0);
    const geojson = bboxToPolygon(bbox);
    const name = r.display_name.split(",").slice(0, 3).join(",").trim();
    onChange({ name, geojson, bbox });
    setQuery(name);
    setOpen(false);
    setResults([]);
  }

  function handleExpand(pct: number) {
    setExpandPct(pct);
    if (!baseBbox.current || !value) return;
    const bbox = expandBbox(baseBbox.current, pct);
    onChange({ name: value.name, geojson: bboxToPolygon(bbox), bbox });
  }

  function clearSelection() {
    onChange(null);
    setQuery("");
    setResults([]);
    setOpen(false);
    baseBbox.current = null;
    setExpandPct(0);
  }

  return (
    <div ref={containerRef}>
      <div style={{ position: "relative", marginBottom: 10 }}>
        <input
          className="form-input"
          value={query}
          onChange={(e) => handleQueryChange(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void runSearch(); } }}
          onFocus={() => results.length > 0 && setOpen(true)}
          aria-label="Place name (press Enter to search)"
          placeholder="Place name, then Enter, e.g. Bellandur Lake, Bengaluru"
          autoComplete="off"
        />
        {loading && (
          <span style={{ position: "absolute", right: 10, top: "50%", transform: "translateY(-50%)", fontSize: 11, color: "var(--text-muted)" }}>
            Searching…
          </span>
        )}
        {value && !loading && (
          <button
            type="button"
            onClick={clearSelection}
            style={{ position: "absolute", right: 8, top: "50%", transform: "translateY(-50%)", background: "none", border: "none", cursor: "pointer", fontSize: 16, color: "var(--text-muted)", lineHeight: 1 }}
            title="Clear selection"
          >
            ×
          </button>
        )}
        {open && results.length > 0 && (
          <div style={{
            position: "absolute", top: "100%", left: 0, right: 0, zIndex: 50,
            background: "var(--surface-card)", border: "1px solid var(--border)",
            borderRadius: 6, boxShadow: "0 4px 12px rgba(0,0,0,0.12)", marginTop: 2, maxHeight: 240, overflowY: "auto",
          }}>
            {results.map((r) => (
              <button
                key={`${r.osm_type}${r.osm_id}`}
                type="button"
                onClick={() => selectResult(r)}
                style={{
                  display: "block", width: "100%", textAlign: "left",
                  padding: "9px 12px", fontSize: 13, background: "none", border: "none",
                  cursor: "pointer", color: "var(--text-primary)", borderBottom: "1px solid var(--border)",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.background = "var(--accent-light)")}
                onMouseLeave={(e) => (e.currentTarget.style.background = "none")}
              >
                {r.display_name}
              </button>
            ))}
            <div style={{ padding: "6px 12px", fontSize: 10, color: "var(--text-muted)" }}>{OSM_ATTRIBUTION}</div>
          </div>
        )}
      </div>
      {searchError && <div role="status" style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 8 }}>{searchError}</div>}

      {value ? (
        <div>
          <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>
            Area: <strong>{value.name}</strong>
            <span style={{ marginLeft: 8, fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
              [{value.bbox.map((n) => n.toFixed(3)).join(", ")}]
            </span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
            <span style={{ fontSize: 11, fontWeight: 600, color: "var(--text-secondary)", whiteSpace: "nowrap" }}>
              Expand area
            </span>
            <input
              type="range"
              min={0}
              max={300}
              step={5}
              value={expandPct}
              onChange={(e) => handleExpand(Number(e.target.value))}
              style={{ flex: 1 }}
            />
            <span style={{ fontSize: 11, color: "var(--text-muted)", minWidth: 36, textAlign: "right" }}>
              +{expandPct}%
            </span>
          </div>
          <PreviewMap selection={value} />
        </div>
      ) : (
        <div style={{ height: 220, borderRadius: 6, border: "1px dashed var(--border)", display: "flex", alignItems: "center", justifyContent: "center", color: "var(--text-muted)", fontSize: 13 }}>
          Search for a place to set the area of interest
        </div>
      )}
    </div>
  );
}
