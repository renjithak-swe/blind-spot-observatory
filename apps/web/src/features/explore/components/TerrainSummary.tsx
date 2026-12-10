/**
 * Terrain context for the selected area: elevation from the Copernicus DEM.
 * A static surface from 2010-2015, so it is shown as context, never as an observation of the period.
 */
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../../../shared/api/client";

interface Terrain {
  status: "ok" | "partial" | "no_data";
  min_m: number | null; max_m: number | null; mean_m: number | null; relief_m: number | null;
  sample_spacing_m: number | null; limits: string[]; attribution: string; source: string;
}

export function TerrainSummary({ aoi }: { aoi: { type: string; coordinates: unknown } }) {
  const q = useQuery({
    queryKey: ["terrain", aoi],
    queryFn: ({ signal }) => apiFetch<Terrain>("/api/v1/terrain/summary", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ aoi }), signal,
    }),
    retry: false,
  });
  const note: React.CSSProperties = { margin: 0, fontSize: 11, lineHeight: 1.5 };
  if (q.isLoading) return <p style={note} role="status">Reading elevation…</p>;
  if (q.error || !q.data) return <p style={note} role="status">Elevation is unavailable right now. This says nothing about the place.</p>;
  const t = q.data;
  return (
    <div data-testid="terrain">
      {t.status === "no_data"
        ? <p style={note}>No elevation data for this area (for example open sea). Unknown is not zero height.</p>
        : <p style={note}><strong>{Math.round(t.min_m!)} to {Math.round(t.max_m!)} m</strong> above sea level, mean {Math.round(t.mean_m!)} m, relief {Math.round(t.relief_m!)} m.</p>}
      {t.status === "partial" && <p style={note}>Part of the area has no elevation data, so these figures cover only the rest.</p>}
      <ul style={{ ...note, paddingLeft: 16, marginTop: 4 }}>
        {t.limits.map((l) => <li key={l}>{l}</li>)}
        {t.sample_spacing_m != null && <li>Sample spacing about {t.sample_spacing_m} m.</li>}
      </ul>
      <p style={{ ...note, fontSize: 9, marginTop: 4, opacity: 0.8 }}>{t.source}. {t.attribution}.</p>
    </div>
  );
}
