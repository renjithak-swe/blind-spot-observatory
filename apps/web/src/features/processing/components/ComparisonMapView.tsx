import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { processingApi } from "../api";
import { investigationsApi } from "../../investigations/api";
import { annotationsApi } from "../../annotations/api";
import { InvestigationMap, type RasterLayer, type AnnotationFeature } from "../../../shared/map/InvestigationMap";
import { Spinner } from "../../../shared/components/Spinner";

// Tiles come only from the API (M02-S4): it checks access, picks the stored object and renders it
// with fixed parameters. The browser never names a raster and never reaches the tiler.
// What each operation's layer is, said on the layer itself (a preview is not analysis).
const LAYER_KIND: Record<string, string> = {
  sentinel2_ndvi: "NDVI",
  ndvi_difference: "NDVI difference (later − earlier)",
  source_preview: "Provider true colour, not analysis",
  replay: "Replay check",
};

function experimentTileUrl(experimentId: string): string {
  return `${window.location.origin}/api/v1/processing-experiments/${encodeURIComponent(experimentId)}/tiles/{z}/{x}/{y}.png`;
}

function LayerRow({
  experimentId,
  label,
  enabled,
  onToggle,
  opacity,
  onOpacity,
  onLayer,
}: {
  experimentId: string;
  label: string;
  enabled: boolean;
  onToggle: () => void;
  opacity: number;
  onOpacity: (v: number) => void;
  onLayer: (layer: RasterLayer | null) => void;
}) {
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
    <div style={{ display: "flex", alignItems: "center", gap: 8, padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
      <input type="checkbox" id={`layer-${experimentId}`} checked={enabled} onChange={onToggle} />
      <label htmlFor={`layer-${experimentId}`} style={{ fontSize: 13, flex: 1, cursor: "pointer" }}>
        {label}
        {isLoading && enabled && <span style={{ marginLeft: 6, fontSize: 11, color: "var(--text-muted)" }}>loading…</span>}
        {error && enabled && <span style={{ marginLeft: 6, fontSize: 11, color: "#991B1B" }}>manifest error</span>}
      </label>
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
    </div>
  );
}

export function ComparisonMapView({ investigationId }: { investigationId: string }) {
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

  const activeLayers: RasterLayer[] = succeededJobs
    .filter((j) => enabled[j.job_id] && layerMap[j.job_id])
    .map((j) => ({ ...layerMap[j.job_id]!, opacity: opacity[j.job_id] ?? 0.8 }));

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
          />
        ))}

        {activeLayers.length > 0 && (
          <p style={{ margin: "10px 0 0", fontSize: 11, color: "var(--text-muted)" }}>
            Each layer keeps its own legend; no shared scale is implied. NDVI: colormap rdylgn over −1 to 1. NDVI difference (later − earlier): colormap rdbu over −0.5 to +0.5, blue = higher later, red = lower later; pixels missing in either date are empty, not 0. Source previews: the provider's own true-colour image, clipped to the area; no stretch or colour of ours, and no measurement. Replays draw with their original's legend.
          </p>
        )}
      </div>

      <InvestigationMap
        layers={activeLayers}
        aoiGeojson={inv?.aoi?.geometry_geojson}
        annotations={spatialAnnotations}
      />
    </div>
  );
}
