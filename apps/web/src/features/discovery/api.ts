import { apiFetch } from "../../shared/api/client";

export interface MetadataField {
  name: string;
  value: unknown;
  status: string;
  source: string;
}

export interface CandidateItem {
  provider_id: string;
  collection_id: string;
  provider_item_id: string;
  acquired_at: string;
  acquisition_key: string | null;  // same key = same physical acquisition; null = unknown (T03)
  platform: MetadataField;
  instrument: MetadataField;
  scene_cloud_cover: MetadataField;
  intersects_aoi: MetadataField;
  footprint: Record<string, unknown> | null;
  assets: Array<{ key: string; href: string; media_type: string | null; roles: string[] }>;
  asset_availability: string;
}

export interface DiscoverySearchResponse {
  trace_id: string;
  provider: string;
  provider_endpoint: string;
  collection: string;
  items: CandidateItem[];
  total_returned: number;
  total_matched: number | null;
  truncated: boolean;
  outcome: "complete" | "truncated" | "no_matches";
  cloud_filter: "not_requested" | "provider" | "local";
  distinct_acquisitions: number;
  unknown_identity: number;
}

export interface DiscoverySearchRequest {
  provider: string;
  collection: string;
  aoi: Record<string, unknown>;
  datetime: { start: string; end: string };
  filters?: { maximumSceneCloudCover?: number };
  maxItems?: number;
}

export interface ProviderItem {
  id: string;
  collections: string[];
}

// Static mirror of providers.toml — used as label fallback when API is unavailable.
export const PROVIDERS: Record<string, { label: string; collections: Record<string, string> }> = {
  copernicus: {
    label: "Copernicus Data Space",
    collections: { sentinel2_l2a: "Sentinel-2 L2A (CDSE)" },
  },
  earth_search: {
    label: "Element84 Earth Search",
    collections: { sentinel2_l2a_collection1: "Sentinel-2 C1 L2A (AWS)", landsat_c2_l2: "Landsat 8/9 C2 L2 (search and metadata)", sentinel_1_grd: "Sentinel-1 radar (search and metadata)" },
  },
};

export function bboxToPolygon(w: number, s: number, e: number, n: number) {
  return {
    type: "Polygon",
    coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]],
  };
}

export const discoveryApi = {
  search(req: DiscoverySearchRequest, signal?: AbortSignal): Promise<DiscoverySearchResponse> {
    return apiFetch("/api/v1/discovery/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal,
    });
  },
  providers(): Promise<ProviderItem[]> {
    return apiFetch("/api/v1/discovery/providers");
  },
};

// T02: each failure says what is (not) known. None of them means "no scenes here".
const FAILURES: Record<string, string> = {
  provider_timeout: "The catalogue did not answer in time. Nothing is known about this area yet; this is not an empty result.",
  provider_error: "The catalogue returned an error. Nothing is known about this area yet; this is not an empty result.",
  provider_not_configured: "This catalogue is not configured here.",
  provider_disabled: "This catalogue is switched off here.",
  collection_not_supported: "This collection is not offered by the chosen catalogue.",
};

export function describeDiscoveryError(err: unknown): string {
  const raw = err instanceof Error ? err.message : String(err);
  try {
    const d = JSON.parse(raw) as { error?: string; message?: string };
    if (d.error && FAILURES[d.error]) return FAILURES[d.error];
    if (d.message) return d.message;
  } catch { /* plain-text detail */ }
  return raw;
}
