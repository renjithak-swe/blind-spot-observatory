import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { processingApi, type JobSummary, type PointValue } from "../api";
import { investigationsApi } from "../../investigations/api";
import { annotationsApi } from "../../annotations/api";
import { InvestigationMap, type RasterLayer, type AnnotationFeature, type MapView } from "../../../shared/map/InvestigationMap";
import { experimentTileUrl } from "../../../shared/map/tileProtocol";
import { Spinner } from "../../../shared/components/Spinner";
import { apiFetch } from "../../../shared/api/client";
import { limitationsApi } from "../../limitations/api";
import { ManifestSummary } from "./ProcessingPanel";

// Method, provenance and limitations of one layer, inside the comparison view (approval §7).
function LayerDetails({ job }: { job: JobSummary }) {
  const { data: manifest } = useQuery({
    queryKey: ["manifest", job.experiment_id],
    queryFn: () => processingApi.getManifest(job.experiment_id),
  });
  const version = job.product_version_id;
  const { data: trace } = useQuery({
    queryKey: ["provenance-version", version],
    queryFn: () => apiFetch<{ derived_from: string[] }>(`/api/v1/provenance/evidence-version/${version}`),
    enabled: !!version,
  });
  // Limitations recorded on the product itself and on the source scenes it was derived from.
  const versions = [version, ...(trace?.derived_from ?? [])].filter((v): v is string => !!v);
  const { data: limitations } = useQuery({
    queryKey: ["layer-limitations", ...versions],
    queryFn: async () => [...new Map((await Promise.all(versions.map((v) => limitationsApi.listForVersion(v))))
      .flat().map((l) => [l.limitation_id, l])).values()],
    enabled: versions.length > 0,
  });
  return (
    <div style={{ margin: "4px 0 8px 24px", fontSize: 12, display: "grid", gap: 8 }}>
      <section aria-label="Method details">
        <div style={{ fontWeight: 600 }}>Method</div>
        {manifest ? <ManifestSummary m={manifest.manifest} /> : <Spinner label="Loading method…" />}
      </section>
      <section aria-label="Provenance">
        <div style={{ fontWeight: 600 }}>Provenance</div>
        {!version ? <span>No evidence record: a {job.operation_name.replace(/_/g, " ")} is not evidence (inputs are in the method above).</span>
          : !trace ? <Spinner label="Loading provenance…" />
          : <span>Evidence version <code>{version.slice(0, 8)}</code>, derived from {trace.derived_from.length} version(s):{" "}
              {trace.derived_from.map((d) => <code key={d} style={{ marginRight: 6 }}>{d.slice(0, 8)}</code>)}</span>}
      </section>
      <section aria-label="Limitations">
        <div style={{ fontWeight: 600 }}>Limitations recorded</div>
        {!version ? <span>None recorded for a view that is not evidence; see the Blind Spots tab.</span>
          : !limitations ? <Spinner label="Loading limitations…" />
          : limitations.length === 0 ? <span>None recorded on this product or its source scenes. That is not the same as none existing.</span>
          : <ul style={{ margin: 0, paddingLeft: 18 }}>{limitations.map((l) => <li key={l.limitation_id}>{l.category}: {l.description}</li>)}</ul>}
      </section>
    </div>
  );
}

// Tiles come only from the API (M02-S4): it checks access, picks the stored object and renders it
// with fixed parameters. The browser never names a raster and never reaches the tiler.
// What each operation's layer is, said on the layer itself (a preview is not analysis).
const LAYER_KIND: Record<string, string> = {
  sentinel2_ndvi: "NDVI",
  landsat_ndvi: "NDVI (Landsat)",
  ndvi_difference: "NDVI difference (later − earlier)",
  source_preview: "Provider true colour, not analysis",
  replay: "Replay check",
  missingness: "Missing map (where the scene is usable, and why not)",
};
// Raster codes of missingness 1.0.0 (worker missingness.CLASSES).
const MISSINGNESS_CODES: Record<number, string> = { 1: "not observed (outside the footprint)", 2: "no data in the file",
  3: "obscured", 4: "observed, unusable for the method", 5: "quality unknown", 6: "usable for the method" };

function LayerRow({
  experimentId,
  label,
  enabled,
  onToggle,
  opacity,
  onOpacity,
  onLayer,
  side,
  onSide,
  job,
}: {
  experimentId: string;
  label: string;
  enabled: boolean;
  onToggle: () => void;
  opacity: number;
  onOpacity: (v: number) => void;
  onLayer: (layer: RasterLayer | null) => void;
  side?: "left" | "right";
  onSide: (v: "left" | "right") => void;
  job: JobSummary;
}) {
  const [open, setOpen] = useState(false);
  const { data: manifest, isLoading, error } = useQuery({
    queryKey: ["manifest", experimentId],
    queryFn: () => processingApi.getManifest(experimentId),
    enabled,
  });

  // Publish layer config upward when manifest arrives or enabled changes. In an effect, not during
  // render: a new layer object per render looped parent updates (React error #185, found in S2A).
  // Opacity is applied by the parent, so it is not a dependency here.
  useEffect(() => {
    if (enabled && manifest) {
      onLayer({ id: experimentId, tileUrl: experimentTileUrl(experimentId), opacity, label });
    } else if (!enabled) {
      onLayer(null);
    }
  }, [enabled, manifest, experimentId, label]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div style={{ borderBottom: "1px solid var(--border)" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 8, padding: "6px 0" }}>
      <input type="checkbox" id={`layer-${experimentId}`} checked={enabled} onChange={onToggle} />
      <label htmlFor={`layer-${experimentId}`} style={{ fontSize: 13, flex: 1, cursor: "pointer" }}>
        {label}
        {isLoading && enabled && <span style={{ marginLeft: 6, fontSize: 11, color: "var(--text-muted)" }}>loading…</span>}
        {error && enabled && <span style={{ marginLeft: 6, fontSize: 11, color: "#991B1B" }}>manifest error</span>}
      </label>
      {enabled && manifest && side && (
        <select value={side} onChange={(e) => onSide(e.target.value as "left" | "right")} aria-label="Map side" style={{ fontSize: 11 }}>
          <option value="left">Left map</option>
          <option value="right">Right map</option>
        </select>
      )}
      {enabled && manifest && (
        <input
          type="range"
          min={0}
          max={1}
          step={0.05}
          value={opacity}
          onChange={(e) => onOpacity(Number(e.target.value))}
          style={{ width: 80 }}
          aria-label="Layer opacity"
        />
      )}
      {enabled && manifest && (
        <span style={{ fontSize: 11, color: "var(--text-muted)", width: 32, textAlign: "right" }}>
          {Math.round(opacity * 100)}%
        </span>
      )}
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}
              style={{ fontSize: 11, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "2px 6px", cursor: "pointer" }}>
        {open ? "Hide about" : "About"}
      </button>
    </div>
    {open && <LayerDetails job={job} />}
    </div>
  );
}

export function ComparisonMapView({ investigationId, initialSplit = false }: { investigationId: string; initialSplit?: boolean }) {
  const { data: jobs, isLoading } = useQuery({
    queryKey: ["processing-jobs", investigationId],
    queryFn: () => processingApi.listJobs(investigationId),
  });

  const { data: inv } = useQuery({
    queryKey: ["investigation", investigationId],
    queryFn: () => investigationsApi.get(investigationId),
  });

  const { data: annotationsData } = useQuery({
    queryKey: ["annotations", investigationId],
    queryFn: () => annotationsApi.list(investigationId),
  });

  const spatialAnnotations: AnnotationFeature[] = (annotationsData ?? [])
    .filter((a) => a.annotation_type === "SPATIAL" && a.geometry_geojson)
    .map((a) => ({
      id: a.id,
      geometry_geojson: a.geometry_geojson!,
      description: a.description,
      epistemic_class: a.epistemic_class,
      annotation_type: a.annotation_type,
    }));

  const succeededJobs = jobs?.filter((j) => j.status === "SUCCEEDED") ?? [];

  const [enabled, setEnabled] = useState<Record<string, boolean>>({});
  const [opacity, setOpacity] = useState<Record<string, number>>({});
  const [layerMap, setLayerMap] = useState<Record<string, RasterLayer | null>>({});

  function toggleLayer(id: string) {
    setEnabled((prev) => ({ ...prev, [id]: !prev[id] }));
    if (!opacity[id]) setOpacity((prev) => ({ ...prev, [id]: 0.8 }));
  }

  function updateLayer(id: string, layer: RasterLayer | null) {
    setLayerMap((prev) => {
      if (prev[id] === layer) return prev;
      return { ...prev, [id]: layer };
    });
  }

  // Side by side: two synchronized maps, each layer assigned to one side (Many Eyes Lens).
  const [split, setSplit] = useState(initialSplit);
  const [side, setSide] = useState<Record<string, "left" | "right">>({});
  const [view, setView] = useState<MapView | null>(null);
  const [inspected, setInspected] = useState<{ lng: number; lat: number; rows: Array<{ job: JobSummary; label: string; result: PointValue | null; error?: string }> } | null>(null);

  const activeJobs = succeededJobs.filter((j) => enabled[j.job_id] && layerMap[j.job_id]);
  const layersFor = (which: "left" | "right" | "all"): RasterLayer[] => activeJobs
    .filter((j) => which === "all" || (side[j.job_id] ?? "left") === which)
    .map((j) => ({ ...layerMap[j.job_id]!, opacity: opacity[j.job_id] ?? 0.8 }));
  const activeLayers = layersFor("all");

  // Pixel inspection: the stored value of each visible layer at the clicked point.
  async function inspect(at: { lng: number; lat: number }) {
    if (!activeJobs.length) return;
    const rows = await Promise.all(activeJobs.map(async (job) => {
      const label = layerMap[job.job_id]!.label;
      try { return { job, label, result: await processingApi.point(job.experiment_id, at.lng, at.lat) }; }
      catch (e) { return { job, label, result: null, error: String(e) }; }
    }));
    setInspected({ ...at, rows });
  }

  return (
    <div>
      {/* Layer picker */}
      <div
        style={{
          marginBottom: 12,
          background: "var(--surface-card)",
          border: "1px solid var(--border)",
          borderRadius: "var(--radius-md)",
          padding: "var(--spacing-md)",
        }}
      >
        <div style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>
          Map layers (succeeded jobs)
        </div>

        {isLoading && <Spinner label="Loading jobs…" />}

        {!isLoading && !succeededJobs.length && (
          <p style={{ margin: 0, fontSize: 12, color: "var(--text-muted)" }}>
            No SUCCEEDED processing jobs yet. Submit a job in the Processing tab and wait for it to complete.
          </p>
        )}

        {succeededJobs.map((job) => (
          <LayerRow
            key={job.job_id}
            experimentId={job.experiment_id}
            label={`${LAYER_KIND[job.operation_name] ?? job.operation_name} · ${job.experiment_name} (${new Date(job.finished_at!).toLocaleDateString()})`}
            enabled={!!enabled[job.job_id]}
            onToggle={() => toggleLayer(job.job_id)}
            opacity={opacity[job.job_id] ?? 0.8}
            onOpacity={(v) => setOpacity((prev) => ({ ...prev, [job.job_id]: v }))}
            onLayer={(layer) => updateLayer(job.job_id, layer)}
            side={split ? (side[job.job_id] ?? "left") : undefined}
            onSide={(v) => setSide((prev) => ({ ...prev, [job.job_id]: v }))}
            job={job}
          />
        ))}

        {succeededJobs.length > 0 && (
          <label style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 10, fontSize: 12 }}>
            <input type="checkbox" checked={split} onChange={(e) => setSplit(e.target.checked)} />
            Side by side: two synchronized maps, each layer on the side you choose
          </label>
        )}

        {activeLayers.length > 0 && (
          <p style={{ margin: "10px 0 0", fontSize: 11, color: "var(--text-muted)" }}>
            Each layer keeps its own legend; no shared scale is implied. NDVI: colormap rdylgn over −1 to 1. NDVI difference (later − earlier): colormap rdbu over −0.5 to +0.5, blue = higher later, red = lower later; pixels missing in either date are empty, not 0. Source previews: the provider's own true-colour image, clipped to the area; no stretch or colour of ours, and no measurement. Replays draw with their original's legend. Missing map: green usable, sky blue obscured, orange unusable for the method, purple quality unknown, black no data, grey not observed; the table in Blind Spots gives the areas.
          </p>
        )}
      </div>

      {split ? (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8 }}>
          {(["left", "right"] as const).map((which) => (
            <div key={which} aria-label={`${which} map`}>
              <InvestigationMap
                layers={layersFor(which)}
                aoiGeojson={inv?.aoi?.geometry_geojson}
                annotations={spatialAnnotations}
                onMapClick={inspect}
                view={view}
                onViewChange={setView}
              />
            </div>
          ))}
        </div>
      ) : (
        <InvestigationMap
          layers={activeLayers}
          aoiGeojson={inv?.aoi?.geometry_geojson}
          annotations={spatialAnnotations}
          onMapClick={inspect}
        />
      )}

      <div aria-live="polite" style={{ marginTop: 8, fontSize: 12 }}>
        {activeLayers.length > 0 && !inspected && (
          <p style={{ margin: 0, color: "var(--text-muted)" }}>Click the map to read each visible layer's stored value at that point.</p>
        )}
        {inspected && (
          <table className="data-table" style={{ width: "100%", borderCollapse: "collapse" }}>
            <caption style={{ textAlign: "left", fontWeight: 600, marginBottom: 4 }}>
              Values at {inspected.lat.toFixed(5)}, {inspected.lng.toFixed(5)} (the 10 m pixel containing the point)
            </caption>
            <thead><tr><th style={{ textAlign: "left" }}>Layer</th><th style={{ textAlign: "left" }}>Value</th></tr></thead>
            <tbody>
              {inspected.rows.map(({ job, label, result, error }) => (
                <tr key={job.job_id}>
                  <td>{label}</td>
                  <td style={{ fontFamily: "var(--font-mono)" }}>
                    {error ? `unavailable (${error})`
                      : !result!.inside_raster ? "outside this layer"
                      : result!.value === null ? (job.operation_name === "source_preview" ? "no value (a picture, not a measurement)" : "no valid value: excluded by the mask or outside the area, not 0")
                      : job.operation_name === "source_preview" ? "a picture, not a measurement"
                      : job.operation_name === "missingness" ? (MISSINGNESS_CODES[result!.value] ?? "not in the area")
                      : result!.value.toFixed(4)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
