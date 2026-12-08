import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { processingApi, type JobSummary, type Manifest } from "../api";
import { evidenceApi } from "../../evidence/api";
import { investigationsApi } from "../../investigations/api";
import { Spinner } from "../../../shared/components/Spinner";

const STATUS_STYLE: Record<string, React.CSSProperties> = {
  QUEUED:    { color: "#92400E", background: "#FEF3C7", border: "1px solid #FDE68A" },
  RUNNING:   { color: "#1D4ED8", background: "#EFF6FF", border: "1px solid #BFDBFE" },
  SUCCEEDED: { color: "#065F46", background: "#F0FDF4", border: "1px solid #BBF7D0" },
  FAILED:    { color: "#991B1B", background: "#FEF2F2", border: "1px solid #FECACA" },
};

function statusStyle(s: string): React.CSSProperties {
  return { ...STATUS_STYLE[s] ?? {}, fontSize: 11, fontWeight: 700, padding: "2px 7px", borderRadius: 4 };
}

function JobCard({ job, investigationId }: { job: JobSummary; investigationId: string }) {
  const [showManifest, setShowManifest] = useState(false);
  const qc = useQueryClient();

  const isActive = job.status === "QUEUED" || job.status === "RUNNING";

  // Poll while active
  useQuery({
    queryKey: ["job-status", job.job_id],
    queryFn: async () => {
      const detail = await processingApi.getJob(job.job_id);
      if (detail.status !== job.status) {
        qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] });
      }
      return detail;
    },
    enabled: isActive,
    refetchInterval: isActive ? 5000 : false,
  });

  const { data: manifest } = useQuery({
    queryKey: ["manifest", job.experiment_id],
    queryFn: () => processingApi.getManifest(job.experiment_id),
    enabled: showManifest && job.status === "SUCCEEDED",
  });

  return (
    <div className="card" style={{ marginBottom: 8 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
        <div>
          <span style={{ fontWeight: 600, fontSize: 14 }}>{job.experiment_name}</span>
          <span style={{ marginLeft: 8, fontSize: 12, color: "var(--text-secondary)" }}>
            {job.operation_name} v{job.operation_version}
          </span>
        </div>
        <span style={statusStyle(job.status)}>
          {job.status}
          {isActive && " …"}
        </span>
      </div>

      <div style={{ marginTop: 6, fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)", display: "flex", gap: 12, flexWrap: "wrap" }}>
        <span>Queued {new Date(job.created_at).toLocaleString()}</span>
        {job.started_at && <span>Started {new Date(job.started_at).toLocaleString()}</span>}
        {job.finished_at && <span>Finished {new Date(job.finished_at).toLocaleString()}</span>}
        {job.error_code && <span style={{ color: "#991B1B" }}>Error: {job.error_code}</span>}
      </div>

      {job.status === "SUCCEEDED" && (
        <div style={{ marginTop: 8 }}>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
            <button
              onClick={() => setShowManifest((v) => !v)}
              style={{ fontSize: 12, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "3px 8px", cursor: "pointer", color: "var(--text-secondary)" }}
            >
              {showManifest ? "Hide details" : "View details"}
            </button>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              Use the Map tab to overlay this result. SUCCEEDED ≠ scientifically suitable — review the comparison assessment first.
            </span>
          </div>
          {showManifest && (
            <div style={{ marginTop: 8 }}>
              {manifest ? <ManifestSummary m={manifest.manifest} /> : <Spinner label="Loading manifest…" />}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function SubmitJobForm({ investigationId, onDone }: { investigationId: string; onDone: () => void }) {
  const qc = useQueryClient();

  const { data: evidenceList } = useQuery({
    queryKey: ["investigation-evidence", investigationId],
    queryFn: () => investigationsApi.evidence(investigationId),
  });

  const [name, setName] = useState("");
  const [ev, setEv] = useState("");
  const [version, setVersion] = useState("");

  const { data: investigation } = useQuery({
    queryKey: ["investigation", investigationId],
    queryFn: () => investigationsApi.get(investigationId),
  });
  const aoi = investigation?.aoi ?? null;

  const { data: versions } = useQuery({
    queryKey: ["evidence-versions", ev],
    queryFn: () => evidenceApi.versions(ev),
    enabled: !!ev,
  });

  // sentinel2_ndvi 2.0.0 takes one scene (M05). Comparing two scenes is a separate step, after both
  // products exist, so that incompatible grids or properties can be refused there.
  const mutation = useMutation({
    mutationFn: async () => {
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId,
        name: name.trim(),
        operation_name: "sentinel2_ndvi",
        operation_version: "2.0.0",
        parameters: { cloud_mask_policy: "strict" },
        aoi_version_id: aoi!.id,
        inputs: [{ evidence_version_id: version, input_role: "SCENE", input_order: 0 }],
      });
      return processingApi.queueJob(exp.experiment_id);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] });
      onDone();
    },
  });

  const canSubmit = name.trim() && version && aoi;

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}
    >
      <h3 style={{ margin: "0 0 14px", fontSize: 14, fontWeight: 700 }}>Compute NDVI for one scene</h3>

      <label className="form-label" style={{ marginBottom: 12 }}>
        Job name
        <input className="form-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Bellandur NDVI 23 Nov 2026" required autoFocus />
      </label>

      <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 14 }}>
        <label className="form-label">
          Scene (source observation)
          <select className="form-select" value={ev} onChange={(e) => { setEv(e.target.value); setVersion(""); }}>
            <option value="">— select evidence —</option>
            {evidenceList?.filter((e) => e.evidence_kind === "SOURCE_OBSERVATION").map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
          </select>
        </label>
        {ev && (
          <label className="form-label">
            Version
            <select className="form-select" value={version} onChange={(e) => setVersion(e.target.value)}>
              <option value="">— select version —</option>
              {versions?.map((v) => (
                <option key={v.id} value={v.id}>Version {v.version_number} · {new Date(v.created_at).toLocaleDateString()}</option>
              ))}
            </select>
          </label>
        )}
      </div>

      <div style={{ marginBottom: 12, padding: 10, fontSize: 12, color: "var(--text-secondary)", background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)" }}>
        <div style={{ marginBottom: 6, fontWeight: 600, color: "var(--text-primary)" }}>What will run</div>
        <div style={{ lineHeight: 1.6 }}>
          Operation: <code>sentinel2_ndvi v2.0.0</code>, profile <code>s2-l2a-ndvi-scl-strict/1</code><br />
          Analysis area: {aoi ? (
            <span style={{ color: "var(--text-primary)" }}>investigation area polygon, version {aoi.version_number}</span>
          ) : (
            <span style={{ color: "#92400E" }}>none set. Set a small investigation area first; the server checks its size.</span>
          )}<br />
          Calibration: reflectance = DN × scale + offset, as the source declares for each band, applied once. If the declaration is missing or does not fit the processing baseline, the job fails rather than guessing.<br />
          Excluded pixels (each counted by reason, never set to 0): source nodata; scene classification cloud, cloud shadow, cirrus, saturated or no data; negative reflectance; zero denominator.<br />
          Reported: NDVI raster, valid area and usable coverage of the area, area-weighted mean and percentiles.<br />
          <span style={{ fontWeight: 600, color: "#92400E" }}>Not validated: the method profile awaits scientific review. SUCCEEDED ≠ scientifically suitable.</span>
        </div>
      </div>

      {mutation.error && <div className="error-box" style={{ marginBottom: 10 }}>{String(mutation.error)}</div>}

      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !canSubmit}>
          {mutation.isPending ? "Submitting…" : "Submit job"}
        </button>
        <button type="button" onClick={onDone} style={{ padding: "7px 14px", fontSize: 13, background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function ProcessingPanel({ investigationId }: { investigationId: string }) {
  const [submitting, setSubmitting] = useState(false);

  const { data: jobs, isLoading, error } = useQuery({
    queryKey: ["processing-jobs", investigationId],
    queryFn: () => processingApi.listJobs(investigationId),
    refetchInterval: 10000,
  });

  if (isLoading) return <Spinner label="Loading jobs…" />;
  if (error) return <div className="error-box">{String(error)}</div>;

  return (
    <div>
      {submitting ? (
        <SubmitJobForm investigationId={investigationId} onDone={() => setSubmitting(false)} />
      ) : (
        <div style={{ marginBottom: 16 }}>
          <button className="btn-primary" onClick={() => setSubmitting(true)}>+ Compute NDVI</button>
          <span style={{ marginLeft: 10, fontSize: 12, color: "var(--text-muted)" }}>
            A successful job does not imply scientific suitability — review the comparison assessment first.
          </span>
        </div>
      )}

      {!jobs?.length && !submitting && (
        <div className="empty-state"><p>No processing jobs for this investigation yet.</p></div>
      )}

      {jobs?.map((job) => (
        <JobCard key={job.job_id} job={job} investigationId={investigationId} />
      ))}
    </div>
  );
}

const km2 = (m2?: number) => (m2 === undefined ? "unknown" : m2 < 10_000 ? `${Math.round(m2)} m²` : `${(m2 / 1e6).toFixed(3)} km²`);
const n3 = (v?: number | null) => (v === undefined || v === null ? "none" : v.toFixed(3));

function ManifestSummary({ m }: { m: Manifest }) {
  const st = m.method?.statistics;
  const rp = m.method?.replay;
  return (
    <div style={{ fontSize: 12, background: "var(--surface-raised)", padding: "10px 12px", borderRadius: 4, border: "1px solid var(--border)", lineHeight: 1.6 }}>
      <div><strong>Operation:</strong> {m.operation.name} v{m.operation.version} · produced {new Date(m.produced_at).toLocaleString()}</div>
      <div><strong>Output:</strong> {m.output.crs} · {m.output.shape[1]}×{m.output.shape[0]} px · inputs {m.inputs.length}</div>
      {m.method?.profile && (
        <div><strong>Method profile:</strong> {m.method.profile.id} · <span style={{ color: "#92400E" }}>{m.method.profile.validation === "NOT_VALIDATED" ? "not validated by a scientific reviewer" : m.method.profile.validation}</span></div>
      )}
      {st?.aoi_area_m2 !== undefined && (
        <div><strong>Area:</strong> {km2(st.aoi_area_m2)}; valid {km2(st.valid_area_m2)}; usable coverage {st.usable_coverage == null ? "unknown" : `${(st.usable_coverage * 100).toFixed(1)} %`}
          {st.excluded_area_m2 && <> · excluded (reasons overlap): {Object.entries(st.excluded_area_m2).map(([k, v]) => `${k.replace(/_/g, " ")} ${km2(v)}`).join(", ")}</>}</div>
      )}
      {st?.ndvi !== undefined && (
        <div><strong>NDVI:</strong> {st.ndvi ? `area-weighted mean ${n3(st.ndvi.mean_area_weighted)} · p10 ${n3(st.ndvi.p10)} · median ${n3(st.ndvi.p50)} · p90 ${n3(st.ndvi.p90)}` : "no valid pixels (not zero)"}</div>
      )}
      {st?.common_valid_area_m2 !== undefined && (
        <div><strong>Difference (later − earlier):</strong> {st.difference ? `mean ${n3(st.difference.mean_area_weighted)} · median ${n3(st.difference.p50)}` : "no common valid pixels"} over {km2(st.common_valid_area_m2)} valid in both
          {st.missing_area_m2 && <> · missing: {Object.entries(st.missing_area_m2).map(([k, v]) => `${k.replace(/_/g, " ")} ${km2(v)}`).join(", ")}</>}</div>
      )}
      {rp && (
        <div><strong>Replay:</strong> {rp.reproduced ? "reproduced" : "not reproduced"} · max difference {rp.max_abs_difference ?? "n/a"} over {rp.compared_pixels} pixels (tolerance {rp.tolerance}) · statistics {rp.statistics_equal ? "equal" : "differ"}</div>
      )}
      <div style={{ fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)", wordBreak: "break-all", marginTop: 4 }}>{m.output.s3_uri} · sha256 {m.output.sha256.slice(0, 16)}…</div>
    </div>
  );
}
