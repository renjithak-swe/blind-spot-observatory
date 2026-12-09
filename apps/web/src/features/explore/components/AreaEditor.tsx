// Screen 02-04: the non-drag way to set, move or resize the area. Bounds (N/S/E/W) or a centre
// and radius. Keyboard only works; invalid input is refused inline, never clamped or repaired.
import { useEffect, useState } from "react";
import type { Bbox } from "../../../shared/map/placeSelection";

import { KM_PER_DEG, parseArea, type Mode } from "../areaInput";

const f = (x: number) => x.toFixed(5);

export function AreaEditor({ bbox, onApply, isPolygon = false }: { bbox: Bbox | null; onApply: (b: Bbox) => void; isPolygon?: boolean }) {
  const [mode, setMode] = useState<Mode>("bounds");
  const [v, setV] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {  // follow the map: a click, drag or search refills the fields
    if (!bbox) return;
    const lat = (bbox.n + bbox.s) / 2;
    setV({ n: f(bbox.n), s: f(bbox.s), e: f(bbox.e), w: f(bbox.w), lat: f(lat), lon: f((bbox.e + bbox.w) / 2),
      r: ((bbox.n - bbox.s) / 2 * KM_PER_DEG).toFixed(2) });
    setError(null);
  }, [bbox]);
  const field = (k: string, label: string) => (
    <label key={k} style={{ display: "flex", flexDirection: "column", fontSize: 10, color: "#4A6B55", gap: 2 }}>
      {label}
      <input inputMode="decimal" value={v[k] ?? ""} aria-invalid={!!error}
        onChange={(ev) => setV((o) => ({ ...o, [k]: ev.target.value }))}
        style={{ width: "100%", boxSizing: "border-box", padding: "5px 6px", fontSize: 12, border: "1px solid #C8D8C8", borderRadius: 6, background: "#fff", color: "#1A3A2C", fontFamily: "inherit" }} />
    </label>
  );
  return (
    <details style={{ marginTop: 10 }}>
      <summary style={{ fontSize: 12, color: "#1A3A2C", cursor: "pointer", fontWeight: 600 }}>Enter coordinates instead</summary>
      <form aria-label="Area by coordinates" onSubmit={(ev) => {
        ev.preventDefault();
        const r = parseArea(mode, v);
        if (typeof r === "string") setError(r); else { setError(null); onApply(r); }
      }} style={{ marginTop: 8 }}>
        <div role="radiogroup" aria-label="How to enter the area" style={{ display: "flex", gap: 10, fontSize: 11, marginBottom: 6 }}>
          {(["bounds", "radius"] as const).map((m) => (
            <label key={m} style={{ display: "flex", gap: 4, alignItems: "center", color: "#1A3A2C" }}>
              <input type="radio" name="area-mode" checked={mode === m} onChange={() => { setMode(m); setError(null); }} />
              {m === "bounds" ? "North/south/east/west" : "Centre and radius"}
            </label>
          ))}
        </div>
        <div style={{ display: "grid", gridTemplateColumns: mode === "bounds" ? "1fr 1fr" : "1fr 1fr 1fr", gap: 6 }}>
          {mode === "bounds"
            ? [field("n", "North (lat)"), field("s", "South (lat)"), field("w", "West (lon)"), field("e", "East (lon)")]
            : [field("lat", "Centre lat"), field("lon", "Centre lon"), field("r", "Radius km")]}
        </div>
        {isPolygon && <p style={{ margin: "4px 0 0", fontSize: 10, color: "#9B4E2F" }}>Your drawn polygon is shown here by its bounds. Applying coordinates replaces it with this rectangle.</p>}
        {mode === "radius" && <p style={{ margin: "4px 0 0", fontSize: 10, color: "#7A9E82" }}>The area is the square that contains this circle.</p>}
        {error && <p role="alert" style={{ margin: "6px 0 0", fontSize: 11, color: "#9B4E2F" }}>{error}</p>}
        <button type="submit" style={{ marginTop: 8, padding: "6px 12px", fontSize: 12, fontWeight: 600, borderRadius: 6, border: "1px solid #1A3A2C", background: "#1A3A2C", color: "#F5F0E8", cursor: "pointer", fontFamily: "inherit" }}>
          Set area
        </button>
      </form>
    </details>
  );
}
