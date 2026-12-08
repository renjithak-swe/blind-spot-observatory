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
    collections: { sentinel2_l2a_collection1: "Sentinel-2 C1 L2A (AWS)" },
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
