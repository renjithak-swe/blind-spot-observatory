// Place search through the BSO broker (A04, M03-S1). The browser never calls a geocoder directly:
// the server enforces explicit submit, a shared cache and the public Nominatim rate limit, and
// returns only these fields. Results come from OpenStreetMap and must show its attribution.
import { apiFetch } from "./client";

export interface PlaceResult {
  display_name: string;
  lat: string;
  lon: string;
  boundingbox: [string, string, string, string]; // south, north, west, east (Nominatim order)
  osm_type: string;
  osm_id: number;
}

export interface PlaceSearchResponse {
  results: PlaceResult[];
  attribution: string;
  /** Set when the full query found nothing and these are the results for a shorter, trailing part of it. */
  matched_query?: string | null;
}

export const OSM_ATTRIBUTION = "© OpenStreetMap contributors";

export function searchPlaces(q: string, signal?: AbortSignal): Promise<PlaceSearchResponse> {
  return apiFetch<PlaceSearchResponse>("/api/v1/places/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ q }),
    signal,
  });
}
