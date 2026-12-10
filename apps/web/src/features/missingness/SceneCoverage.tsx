/**
 * What the ticked scenes did and did not see inside the area: computed on request from each scene's
 * own quality mask, not saved, not evidence. Shares of area, never a confidence score.
 */
import { useEffect, useRef } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { discoveryApi } from "../discovery/api";
import maplibregl from "maplibre-gl";
import { apiFetch } from "../../shared/api/client";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../shared/map/basemap";
import type { CompareCandidate } from "../../shared/map/placeSelection";
import { C, formatDate } from "../explore/pages/PlaceObservatoryPage";

export interface Pass { sensor: "sentinel2" | "landsat" | "sentinel1"; date: string; satellite: string; item_ids: string[]; clear_share: number; obscured_share: number; outside_share: number; doubtful_share: number }
export interface Coverage {
  policy: { id: string; validation: string }; area_m2: number; cell_m: number;
  class_share: Record<"clear" | "radar_only" | "obscured" | "not_assessed" | "not_observed", number>;
  clear_looks_share: Record<"0" | "1" | "2+", number>; passes: Pass[]; records: string[]; not_read: string[];
  image_corners: [number, number][]; images: { coverage: string; clear_looks: string };
  findings: Finding[]; pairs: Pair[]; unanswered: { property: string; label: string; could: string[] }[];
}
export interface Finding { kind: "insight" | "blind_spot" | "next"; title: string; text: string; rule: string; numbers: Record<string, number>; records: string[]; action: string | null; epistemic_class: string | null }
export interface Pair { a: number; b: number; a_label: string; b_label: string; can_subtract: boolean; reasons: string[]; common_clear_share: number | null }
type Aoi = { type: string; coordinates: unknown };

export const sensorOf = (collection: string) => collection.startsWith("landsat") ? "landsat" as const : collection.startsWith("sentinel_1") ? "sentinel1" as const : "sentinel2" as const;
const NAME = { sentinel2: "Sentinel-2", landsat: "Landsat", sentinel1: "Sentinel-1 radar" };
export const pct = (v: number) => `${Math.round(v * 100)}%`;

export const LEGEND = {
  coverage: [["Seen clearly (optical)", "#009E73"], ["Radar only: structure, not colour", "#7B61B8"], ["Cloud, shadow or unusable every time", "#56B4E9"], ["Not assessed (scene unread)", "#E69F00"], ["Not seen by these scenes", "#BDBDBD"]],
  clear_looks: [["No clear optical look", "#D55E00"], ["One clear look", "#F0E442"], ["Two or more", "#009E73"]],
};

// With nothing ticked, the newest scenes of each kind: a mix, so radar and Landsat are not crowded out by Sentinel-2 tiles.
const NEWEST = [["sentinel2_l2a_collection1", 4], ["sentinel_1_grd", 2], ["landsat_c2_l2", 2]] as const;
const DAYS = 60;

export function useNewestScenes(aoi: Aoi | null, enabled: boolean) {
  const end = new Date(), start = new Date(end.getTime() - DAYS * 86_400_000);
  const day = (d: Date) => d.toISOString().slice(0, 10);
  const searches = useQueries({ queries: NEWEST.map(([collection, take]) => ({
    queryKey: ["newest-scenes", aoi, collection, day(end)], enabled: !!aoi && enabled, retry: false, staleTime: Infinity,
    queryFn: async ({ signal }: { signal: AbortSignal }) => {
      const found = await discoveryApi.search({ provider: "earth_search", collection, aoi: aoi as unknown as Record<string, unknown>,
        datetime: { start: `${day(start)}T00:00:00Z`, end: `${day(end)}T23:59:59Z` }, maxItems: 100 }, signal);
      return [...found.items].sort((a, b) => b.acquired_at.localeCompare(a.acquired_at)).slice(0, take);
    },
  })) });
  const loading = searches.some((q) => q.isLoading);
  const scenes: CompareCandidate[] = loading ? [] : searches.flatMap((q) => q.data ?? [])
    .map((i) => ({ provider: i.provider_id, collection: i.collection_id, itemId: i.provider_item_id, acquiredAt: i.acquired_at, item: i }));
  return { scenes, loading, failed: searches.filter((q) => q.error).length, days: DAYS };
}

export function useCoverage(aoi: Aoi | null, scenes: CompareCandidate[] | undefined) {
  const body = scenes?.map((s) => ({ sensor: sensorOf(s.collection), item_id: s.itemId }));
  return useQuery({
    queryKey: ["coverage", aoi, body],
    queryFn: ({ signal }) => apiFetch<Coverage>("/api/v1/coverage", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ aoi, scenes: body }), signal }),
    enabled: !!aoi && !!body?.length, retry: false, staleTime: Infinity,
  });
}

export function CoverageMap({ data, aoi, layer }: { data: Coverage; aoi: Aoi; layer: "coverage" | "clear_looks" }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const lons = data.image_corners.map((c) => c[0]), lats = data.image_corners.map((c) => c[1]);
    const map = new maplibregl.Map({
      container: ref.current,
      style: { version: 8, sources: { esri: { type: "raster", tileSize: 256, attribution: ESRI_IMAGERY_ATTRIBUTION, tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"] } },
        layers: [{ id: "base", type: "raster", source: "esri" }] },
      bounds: [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]], fitBoundsOptions: { padding: 24 },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.on("load", () => {
      map.addSource("cov", { type: "image", url: data.images[layer], coordinates: data.image_corners as [[number, number], [number, number], [number, number], [number, number]] });
      map.addLayer({ id: "cov", type: "raster", source: "cov", paint: { "raster-resampling": "nearest" } });
      map.addSource("aoi", { type: "geojson", data: { type: "Feature", geometry: aoi as GeoJSON.Geometry, properties: {} } });
      map.addLayer({ id: "aoi", type: "line", source: "aoi", paint: { "line-color": "#fff", "line-width": 2 } });
    });
    return () => map.remove();
  }, [data, aoi, layer]);
  return (
    <>
      <div ref={ref} role="img" aria-label={layer === "coverage" ? "Map of what these scenes saw inside the area" : "Map of how many clear optical looks each part of the area had"} style={{ height: 380, borderRadius: 8, overflow: "hidden" }} />
      <ul style={{ display: "flex", flexWrap: "wrap", gap: "4px 14px", listStyle: "none", margin: "8px 0 0", padding: 0, fontSize: 11, color: C.ink }}>
        {LEGEND[layer].map(([label, color]) => <li key={label} style={{ display: "flex", alignItems: "center", gap: 5 }}><span aria-hidden="true" style={{ width: 12, height: 12, borderRadius: 3, background: color }} />{label}</li>)}
      </ul>
      <p style={{ fontSize: 10, color: C.muted, margin: "6px 0 0", lineHeight: 1.5 }}>
        Computed now from the quality masks of {data.records.length} scene record{data.records.length === 1 ? "" : "s"} ({data.policy.id}, not validated), via Microsoft Planetary Computer, on a {data.cell_m} m grid (nearest value). Not saved, not evidence. Cloud masks miss some cloud.
        {data.not_read.length > 0 && ` Could not be read: ${data.not_read.join(", ")}.`}
      </p>
    </>
  );
}

/** One row per pass: what it saw of THIS area, next to the scene-wide cloud figure people usually see. */
export function PassTable({ data, scenes }: { data: Coverage; scenes: CompareCandidate[] }) {
  const sceneWide = (p: Pass) => {
    const v = scenes.filter((s) => p.item_ids.includes(s.itemId)).map((s) => s.item.scene_cloud_cover.value).filter((x): x is number => typeof x === "number");
    return p.sensor === "sentinel1" ? "does not apply" : v.length ? v.map((x) => `${Math.round(x)}%`).join(", ") : "not reported";
  };
  const th: React.CSSProperties = { textAlign: "left", padding: "4px 6px", borderBottom: `1px solid ${C.line}` };
  const td: React.CSSProperties = { padding: "4px 6px" };
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ width: "100%", fontSize: 12, color: C.ink, borderCollapse: "collapse" }}>
        <caption style={{ textAlign: "left", fontSize: 11, color: C.muted, paddingBottom: 6 }}>Shares of your area, oldest first. Tiles of one satellite on one day are counted once.</caption>
        <thead><tr>{["Date", "Sensor", "Seen clearly", "Cloud or shadow", "Not covered", "Cloud over whole scene"].map((h) => <th key={h} scope="col" style={th}>{h}</th>)}</tr></thead>
        <tbody>{data.passes.map((p) => (
          <tr key={`${p.satellite}-${p.date}`}>
            <td style={td}>{formatDate(`${p.date}T00:00:00Z`)}</td><td style={td}>{NAME[p.sensor]} ({p.satellite})</td>
            <td style={td}>{p.sensor === "sentinel1" ? `${pct(p.clear_share)} (radar)` : pct(p.clear_share)}</td>
            <td style={td}>{p.sensor === "sentinel1" ? "does not apply" : pct(p.obscured_share)}</td>
            <td style={td}>{pct(p.outside_share)}</td><td style={td}>{sceneWide(p)}</td>
          </tr>))}
        </tbody>
      </table>
    </div>
  );
}

const days = (a: string, b: string) => Math.round((Date.parse(b) - Date.parse(a)) / 86_400_000);

/** "Why are there blind spots here?", from the computed numbers only. */
export function reasons(data: Coverage): { title: string; text: string }[] {
  const optical = data.passes.filter((p) => p.sensor !== "sentinel1");
  const radar = data.passes.filter((p) => p.sensor === "sentinel1");
  const out: { title: string; text: string }[] = [];
  if (optical.length) {
    const worst = [...optical].sort((a, b) => b.obscured_share - a.obscured_share)[0];
    out.push({ title: "Cloud cover", text: worst.obscured_share < 0.005 ? "No cloud or shadow was flagged over your area in these optical scenes."
      : `Up to ${pct(worst.obscured_share)} of your area was cloud or shadow (${NAME[worst.sensor]}, ${formatDate(`${worst.date}T00:00:00Z`)}). ${pct(data.clear_looks_share["0"])} had no clear optical look in any chosen scene.` });
    const good = [...new Set(optical.filter((p) => p.clear_share >= 0.5).map((p) => p.date))].sort();
    const gap = good.slice(1).map((d, i) => [days(good[i], d), good[i], d] as const).sort((a, b) => b[0] - a[0])[0];
    out.push({ title: "Temporal gaps", text: good.length === 0 ? "No chosen optical date saw at least half of your area clearly."
      : !gap ? `Only one chosen date (${formatDate(`${good[0]}T00:00:00Z`)}) saw at least half of your area clearly, so change cannot be judged.`
      : `Between dates that saw at least half of your area clearly, the longest gap is ${gap[0]} day${gap[0] === 1 ? "" : "s"} (${formatDate(`${gap[1]}T00:00:00Z`)} to ${formatDate(`${gap[2]}T00:00:00Z`)}). Nothing in these scenes shows what happened in between.` });
    const best = optical.some((p) => p.sensor === "sentinel2") ? 10 : 30;
    out.push({ title: "Resolution limits", text: `The finest chosen optical grid is ${best} m, so things narrower than about ${best * 2} m blend into their surroundings. Your area is about ${Math.round(data.area_m2 / best ** 2).toLocaleString("en-GB")} such pixels.` });
  } else {
    out.push({ title: "No optical scene", text: "Only radar was chosen: nothing about colour or vegetation greenness was observed." });
  }
  out.push({ title: "Sensor differences", text: radar.length
    ? `Radar saw the surface on ${radar.length} date${radar.length === 1 ? "" : "s"} regardless of cloud${data.class_share.radar_only >= 0.005 ? `, and is the only view of ${pct(data.class_share.radar_only)} of your area` : ""}. It measures structure and roughness, not reflected light.`
    : "No radar scene was chosen. Radar sees through cloud; ticking one shows what it can add." });
  return out;
}
