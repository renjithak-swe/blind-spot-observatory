// AOI check (M03-S1). The server canonicalises the geometry and decides discovery and per-method
// analysis eligibility; the client repeats none of those rules. Geometry goes in the body (T31).
import { apiFetch } from "./client";

export interface Eligibility { eligible: boolean; max_km2: number }

export interface AoiCheck {
  geometry: GeoJSON.Geometry;
  area_km2: number;
  bbox: [number, number, number, number];
  discovery: Eligibility;
  analysis: Record<string, Eligibility>;
}

export function validateAoi(geometry: GeoJSON.Geometry, signal?: AbortSignal): Promise<AoiCheck> {
  return apiFetch<AoiCheck>("/api/v1/aoi/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ geometry }),
    signal,
  });
}
