import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  PROVIDERS,
  describeDiscoveryError,
  bboxToPolygon,
  discoveryApi,
  type CandidateItem,
  type DiscoverySearchRequest,
  type ProviderItem,
} from "../api";
import { evidenceApi } from "../../evidence/api";
import { Spinner } from "../../../shared/components/Spinner";
import { itemThumbnailUrl } from "../thumbnailPolicy";
import { validateAoi, type AoiCheck } from "../../../shared/api/aoi";

const FALLBACK_BBOX = { w: 77.60, s: 12.88, e: 77.70, n: 12.95 };

function bboxFromGeojson(geojson: string | null | undefined): typeof FALLBACK_BBOX {
  if (!geojson) return FALLBACK_BBOX;
  try {
    const geom = JSON.parse(geojson);
    const coords = (geom.type === "Feature" ? geom.geometry : geom).coordinates;
    if (!coords) return FALLBACK_BBOX;
    const lons: number[] = [], lats: number[] = [];
    function ex(c: unknown): void {
      if (!Array.isArray(c)) return;
      if (typeof c[0] === "number") { lons.push(c[0] as number); lats.push(c[1] as number); }
      else c.forEach(ex);
    }
    ex(coords);
    if (!lons.length) return FALLBACK_BBOX;
    return { w: Math.min(...lons), s: Math.min(...lats), e: Math.max(...lons), n: Math.max(...lats) };
  } catch { return FALLBACK_BBOX; }
}

function cloudValue(item: CandidateItem): string {
  const v = item.scene_cloud_cover.value;
  if (v == null) return "—";
  return `${Number(v).toFixed(1)}%`;
}

function shortId(id: string): string {
  return id.length > 36 ? id.slice(0, 36) + "…" : id;
}

function CandidateCard({ item, investigationId }: { item: CandidateItem; investigationId?: string }) {
  const qc = useQueryClient();
  const platform = String(item.platform.value ?? "Unknown platform");
  const instrument = String(item.instrument.value ?? "");
  const date = item.acquired_at ? item.acquired_at.slice(0, 10) : "—";
  const cloud = cloudValue(item);
  const [thumbFailed, setThumbFailed] = useState(false);
  const thumbnail = thumbFailed ? null : itemThumbnailUrl(item); // reviewed provider origins only

  const register = useMutation({
    mutationFn: () =>
      evidenceApi.register(investigationId!, {
        provider: item.provider_id,
        collection: item.collection_id,
        provider_item_id: item.provider_item_id,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investigation-evidence", investigationId] });
    },
  });

  const registered = register.isSuccess;
  const registeredVersion = register.data?.version_number;

  return (
    <div className="card" style={{ marginBottom: 8, padding: 0, overflow: "hidden" }}>
      {thumbnail ? (
        <img
          src={thumbnail}
          alt={`${platform} scene ${date}`}
          referrerPolicy="no-referrer"
          style={{ width: "100%", height: 120, objectFit: "cover", display: "block", borderRadius: "var(--radius-md) var(--radius-md) 0 0" }}
          loading="lazy"
          onError={() => setThumbFailed(true)}
        />
      ) : (
        <div className="thumbnail-unavailable" role="img" aria-label="Thumbnail unavailable">
          Thumbnail unavailable
        </div>
      )}
      <div style={{ padding: "10px 14px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
        <div>
          <span style={{ fontWeight: 600, fontSize: 14 }}>{platform}</span>
          {instrument && (
            <span style={{ marginLeft: 6, fontSize: 12, color: "var(--text-secondary)" }}>· {instrument}</span>
          )}
        </div>
        <span style={{ fontSize: 13, color: "var(--text-secondary)", whiteSpace: "nowrap" }}>{date}</span>
      </div>
      <div style={{ marginTop: 4, fontSize: 12, color: "var(--text-muted)", display: "flex", gap: 16, flexWrap: "wrap" }}>
        <span>Cloud: <strong style={{ color: "var(--text-primary)" }}>{cloud}</strong></span>
        <span style={{ fontFamily: "var(--font-mono)", wordBreak: "break-all" }}>{shortId(item.provider_item_id)}</span>
      </div>
      <div style={{ marginTop: 4, fontSize: 11, color: "var(--text-muted)" }}>
        {item.provider_id} · {item.collection_id}
        {item.footprint && (
          <span style={{ marginLeft: 8, color: "var(--color-empirical)" }}>Has footprint</span>
        )}
      </div>

      {investigationId && (
        <div style={{ marginTop: 10, display: "flex", alignItems: "center", gap: 8 }}>
          {registered ? (
            <span style={{ fontSize: 12, color: "var(--ep-empirical-text)", fontWeight: 600 }}>
              ✓ Registered
              {registeredVersion !== undefined && (
                <span style={{ fontWeight: 400, color: "var(--text-muted)", marginLeft: 4 }}>
                  (version {registeredVersion})
                </span>
              )}
            </span>
          ) : (
            <button
              className="btn-primary"
              style={{ fontSize: 12, padding: "5px 10px" }}
              disabled={register.isPending}
              onClick={() => register.mutate()}
            >
              {register.isPending ? "Registering…" : "Add to investigation"}
            </button>
          )}
          {register.isError && (
            <span style={{ fontSize: 11, color: "#991B1B" }}>
              {String(register.error)}
            </span>
          )}
        </div>
      )}
      </div>
    </div>
  );
}

function buildProviderMap(raw: ProviderItem[]): typeof PROVIDERS {
  const out: typeof PROVIDERS = {};
  for (const p of raw) {
    const stat = PROVIDERS[p.id];
    out[p.id] = {
      label: stat?.label ?? p.id.replace(/_/g, " "),
      collections: Object.fromEntries(
        p.collections.map((c) => [c, stat?.collections[c] ?? c.replace(/_/g, " ")])
      ),
    };
  }
  return out;
}

export function DiscoveryPanel({ investigationId, aoiGeojson }: { investigationId?: string; aoiGeojson?: string | null } = {}) {
  const { data: rawProviders } = useQuery({
    queryKey: ["discovery-providers"],
    queryFn: discoveryApi.providers,
    staleTime: 60_000,
  });

  const providerMap = rawProviders?.length ? buildProviderMap(rawProviders) : PROVIDERS;
  const providerKeys = Object.keys(providerMap);
  // Earth Search first: the primary public source (no credentials), and the one whose band assets
  // the worker can read (CDSE assets are s3:// and not fetchable). M04.
  const [provider, setProvider] = useState("earth_search");
  const effectiveProvider = providerMap[provider] ? provider : providerKeys[0];
  const collectionKeys = Object.keys(providerMap[effectiveProvider]?.collections ?? {});
  const [collection, setCollection] = useState("sentinel2_l2a_collection1");
  const effectiveCollection = collectionKeys.includes(collection) ? collection : collectionKeys[0];
  const [dateStart, setDateStart] = useState("2024-01-01");
  const [dateEnd, setDateEnd] = useState("2024-04-01");
  const [cloudMax, setCloudMax] = useState<string>("30");
  const [bbox, setBbox] = useState(() => bboxFromGeojson(aoiGeojson));

  function handleProviderChange(p: string) {
    setProvider(p);
    setCollection(Object.keys(providerMap[p]?.collections ?? {})[0] ?? "");
  }

  // Typed bbox -> the server's canonical check first (M03-S1): area and per-method eligibility come
  // from /aoi/validate; the client mirrors no rule.
  const [aoiCheck, setAoiCheck] = useState<AoiCheck | null>(null);
  const mutation = useMutation({
    mutationFn: async (req: DiscoverySearchRequest) => {
      setAoiCheck(null);
      setAoiCheck(await validateAoi(req.aoi as unknown as GeoJSON.Polygon));
      return discoveryApi.search(req);
    },
  });

  function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    const req: DiscoverySearchRequest = {
      provider: effectiveProvider,
      collection: effectiveCollection,
      aoi: bboxToPolygon(bbox.w, bbox.s, bbox.e, bbox.n),
      datetime: {
        start: dateStart + "T00:00:00Z",
        end: dateEnd + "T23:59:59Z",
      },
      maxItems: 20,
    };
    const cloudNum = parseFloat(cloudMax);
    if (!isNaN(cloudNum)) {
      req.filters = { maximumSceneCloudCover: cloudNum };
    }
    mutation.mutate(req);
  }

  const results = mutation.data;

  return (
    <div>
      <div className="page-header">
        <h2 style={{ fontSize: 16 }}>Discover observations</h2>
        <p>
          Search EO catalogues by area and time window to find candidate observations. No evidence is registered until you explicitly do so.
          {investigationId
            ? ' Results show an "Add to investigation" button — click to register.'
            : " Open an investigation and use its Discover tab to register evidence."}
        </p>
      </div>

      {!aoiGeojson && (
        <div style={{ marginBottom: 14, padding: "8px 12px", background: "#FEF3C7", border: "1px solid #FDE68A", borderRadius: 6, fontSize: 12, color: "#92400E" }}>
          No area of interest set for this investigation — using a default search area. Set an AOI in the Overview tab to search your study area automatically.
        </div>
      )}

      <form onSubmit={handleSearch} style={{ display: "flex", flexDirection: "column", gap: 12, maxWidth: 560 }}>
        {/* Provider + collection */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
            <span style={{ fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)" }}>Provider</span>
            <select
              value={provider}
              onChange={(e) => handleProviderChange(e.target.value)}
              style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
            >
              {providerKeys.map((k) => (
                <option key={k} value={k}>{providerMap[k].label}</option>
              ))}
            </select>
          </label>
          <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
            <span style={{ fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)" }}>Collection</span>
            <select
              value={effectiveCollection}
              onChange={(e) => setCollection(e.target.value)}
              style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
            >
              {Object.entries(providerMap[effectiveProvider]?.collections ?? {}).map(([k, label]) => (
                <option key={k} value={k}>{label}</option>
              ))}
            </select>
          </label>
        </div>

        {/* Date range */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
            <span style={{ fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)" }}>From</span>
            <input
              type="date"
              value={dateStart}
              onChange={(e) => setDateStart(e.target.value)}
              required
              style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
            />
          </label>
          <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
            <span style={{ fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)" }}>To</span>
            <input
              type="date"
              value={dateEnd}
              onChange={(e) => setDateEnd(e.target.value)}
              required
              style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
            />
          </label>
        </div>

        {/* Cloud cover */}
        <label style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, maxWidth: 160 }}>
          <span style={{ fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)" }}>Max cloud cover %</span>
          <input
            type="number"
            value={cloudMax}
            onChange={(e) => setCloudMax(e.target.value)}
            min={0}
            max={100}
            step={5}
            style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
          />
        </label>

        {/* BBox */}
        <fieldset style={{ border: "1px solid var(--border-subtle)", borderRadius: 4, padding: "8px 12px" }}>
          <legend style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em", color: "var(--text-secondary)", padding: "0 4px" }}>Bounding box (decimal degrees)</legend>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 4 }}>
            {(["w", "s", "e", "n"] as const).map((k) => (
              <label key={k} style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12 }}>
                <span style={{ fontWeight: 600, color: "var(--text-secondary)" }}>
                  {{ w: "West (lng)", s: "South (lat)", e: "East (lng)", n: "North (lat)" }[k]}
                </span>
                <input
                  type="number"
                  value={bbox[k]}
                  onChange={(e) => setBbox((b) => ({ ...b, [k]: parseFloat(e.target.value) }))}
                  step={0.001}
                  style={{ padding: "6px 8px", fontSize: 13, borderRadius: 4, border: "1px solid var(--border-subtle)", background: "var(--surface-raised)", color: "var(--text-primary)" }}
                />
              </label>
            ))}
          </div>
          {aoiCheck && (
            <p data-testid="aoi-check" style={{ margin: "8px 0 0", fontSize: 12, color: "var(--text-secondary)" }}>
              {aoiCheck.area_km2.toLocaleString(undefined, { maximumFractionDigits: 1 })} km²
              {Object.entries(aoiCheck.analysis).map(([op, el]) => (
                <span key={op}> · {op}: {el.eligible ? "small enough for analysis" : `discovery only (analysis needs at most ${el.max_km2} km²)`}</span>
              ))}
            </p>
          )}
        </fieldset>

        <div>
          <button
            type="submit"
            disabled={mutation.isPending}
            style={{
              padding: "8px 20px",
              fontSize: 13,
              fontWeight: 600,
              borderRadius: 4,
              border: "none",
              background: "var(--color-empirical)",
              color: "#fff",
              cursor: mutation.isPending ? "not-allowed" : "pointer",
              opacity: mutation.isPending ? 0.7 : 1,
            }}
          >
            {mutation.isPending ? "Searching…" : "Search"}
          </button>
        </div>
      </form>

      {/* Results */}
      {mutation.isPending && (
        <div style={{ marginTop: 24 }}>
          <Spinner label="Querying catalogue…" />
        </div>
      )}

      {mutation.isError && (
        <div style={{ marginTop: 24, padding: 12, background: "var(--surface-raised)", borderRadius: 4, color: "var(--color-error, #b91c1c)", fontSize: 13 }}>
          <span role="alert">Search failed. {describeDiscoveryError(mutation.error)}</span>
        </div>
      )}

      {results && !mutation.isPending && (
        <div style={{ marginTop: 24 }}>
          <div style={{ marginBottom: 12, fontSize: 13, color: "var(--text-secondary)" }}>
            {results.total_returned} result{results.total_returned !== 1 ? "s" : ""}
            {results.distinct_acquisitions !== results.total_returned && results.total_returned > 0 && (
              <span> from {results.distinct_acquisitions} acquisition{results.distinct_acquisitions !== 1 ? "s" : ""}
                {results.unknown_identity > 0 && ` + ${results.unknown_identity} of unknown identity`}</span>
            )}
            {results.total_matched != null && results.total_matched !== results.total_returned && (
              <span> (of {results.total_matched} matched)</span>
            )}
            {results.truncated && <span style={{ color: "var(--color-situated)" }}> · truncated: more scenes exist than were returned; narrow the dates or area</span>}
            {results.cloud_filter === "local" && <span> · cloud filter applied here to reported values (the provider did not apply it); scenes with unreported cloud cover are kept</span>}
            <span style={{ marginLeft: 8, fontFamily: "var(--font-mono)", fontSize: 11 }}>{results.provider_endpoint}</span>
          </div>

          {results.items.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)" }}>No observations found for the selected area, time and filters.</p>
          ) : (
            results.items.map((item) => (
              <CandidateCard key={item.provider_item_id} item={item} investigationId={investigationId} />
            ))
          )}
        </div>
      )}
    </div>
  );
}
