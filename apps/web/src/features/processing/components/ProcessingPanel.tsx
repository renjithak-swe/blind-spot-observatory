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

// Mirrors the API's _REPLAYABLE; the server refuses anything else.
const NDVI_OPERATIONS = new Set(["sentinel2_ndvi", "landsat_ndvi"]);
const REPLAYABLE = new Set(["sentinel2_ndvi 2.0.0", "landsat_ndvi 1.0.0", "ndvi_difference 1.0.0"]);

function JobCard({ job, investigationId }: { job: JobSummary; investigationId: string }) {
  const [showManifest, setShowManifest] = useState(false);
  const qc = useQueryClient();
  const replay = useMutation({
    mutationFn: async () => processingApi.queueJob((await processingApi.replay(job.experiment_id)).experiment_id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] }),
  });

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
            {REPLAYABLE.has(`${job.operation_name} ${job.operation_version}`) && (
              <button
                onClick={() => replay.mutate()}
                disabled={replay.isPending || replay.isSuccess}
                title="Recompute from the exact recorded inputs and compare with this result"
                style={{ fontSize: 12, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "3px 8px", cursor: "pointer", color: "var(--text-secondary)" }}
              >
                {replay.isSuccess ? "Replay queued" : replay.isPending ? "Queuing replay…" : "Replay"}
              </button>
            )}
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              Use the Map tab to overlay this result. SUCCEEDED ≠ scientifically suitable — review the comparison assessment first.
            </span>
          </div>
          {replay.error && <div className="error-box" style={{ marginTop: 6 }}>{String(replay.error)}</div>}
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

  // The method follows the sensor of the chosen scene; the server refuses a mismatch.
  const { data: passport } = useQuery({
    queryKey: ["sensor-passport", version],
    queryFn: () => evidenceApi.passport(version),
    enabled: !!version,
  });
  const platform = String(passport?.acquisition.platform.value ?? "").toLowerCase();
  const landsat = platform.startsWith("landsat");
  const radar = platform.startsWith("sentinel-1");  // NDVI needs red and near-infrared light; radar has neither
  const op = landsat ? { name: "landsat_ndvi", version: "1.0.0", profile: "landsat-c2-l2-ndvi-qa-strict/1" }
    : { name: "sentinel2_ndvi", version: "2.0.0", profile: "s2-l2a-ndvi-scl-strict/1" };

  // Each NDVI method takes one scene (M05). Comparing two scenes is a separate step, after both
  // products exist, so that incompatible grids or properties can be refused there.
  const mutation = useMutation({
    mutationFn: async () => {
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId,
        name: name.trim(),
        operation_name: op.name,
        operation_version: op.version,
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

  const canSubmit = name.trim() && version && aoi && passport && !radar;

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

      {radar ? <p role="status" style={{ fontSize: 12, color: "#92400E" }}>This is a radar scene. NDVI is computed from red and near-infrared light, which radar does not measure. Choose a Sentinel-2 or Landsat scene.</p>
      : <div style={{ marginBottom: 12, padding: 10, fontSize: 12, color: "var(--text-secondary)", background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)" }}>
        <div style={{ marginBottom: 6, fontWeight: 600, color: "var(--text-primary)" }}>What will run</div>
        <div style={{ lineHeight: 1.6 }}>
          Operation: <code>{op.name} v{op.version}</code>, profile <code>{op.profile}</code><br />
          Analysis area: {aoi ? (
            <span style={{ color: "var(--text-primary)" }}>investigation area polygon, version {aoi.version_number}</span>
          ) : (
            <span style={{ color: "#92400E" }}>none set. Set a small investigation area first; the server checks its size.</span>
          )}<br />
          Calibration: reflectance = DN × scale + offset, as the source declares for each band, applied once. If the declaration is missing or does not fit, the job fails rather than guessing.<br />
          {landsat && <>Landsat pixels are read from the Microsoft Planetary Computer copy of this scene (30 m grid), and the manifest records that.<br /></>}
          Excluded pixels (each counted by reason, never set to 0): source nodata; {landsat ? "quality flags for fill, cloud, dilated cloud, cirrus or cloud shadow" : "scene classification cloud, cloud shadow, cirrus, saturated or no data"}; negative reflectance; zero denominator.<br />
          Reported: NDVI raster, valid area and usable coverage of the area, area-weighted mean and percentiles.<br />
          <span style={{ fontWeight: 600, color: "#92400E" }}>Not validated: the method profile awaits scientific review. SUCCEEDED ≠ scientifically suitable.</span>
        </div>
      </div>}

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

function CompareProductsForm({ investigationId, jobs, onDone }: { investigationId: string; jobs: JobSummary[]; onDone: () => void }) {
  const qc = useQueryClient();
  // Only published NDVI products can be differenced; the server decides compatibility and order.
  const products = jobs.filter((j) => j.status === "SUCCEEDED" && NDVI_OPERATIONS.has(j.operation_name) && j.product_version_id);
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const ja = products.find((j) => j.job_id === a);
  const jb = products.find((j) => j.job_id === b);

  const { data: verdict, error: verdictError } = useQuery({
    queryKey: ["compatibility", ja?.product_version_id, jb?.product_version_id],
    queryFn: () => processingApi.compatibility(ja!.product_version_id!, jb!.product_version_id!),
    enabled: !!ja && !!jb && a !== b,
  });

  const mutation = useMutation({
    mutationFn: async () => {
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId,
        name: `NDVI difference: ${ja!.experiment_name} / ${jb!.experiment_name}`.slice(0, 200),
        operation_name: "ndvi_difference",
        operation_version: "1.0.0",
        parameters: {},
        aoi_version_id: ja!.aoi_version_id!,
        // The server orders the two by source acquisition time; roles here are not trusted.
        inputs: [
          { evidence_version_id: ja!.product_version_id!, input_role: "earlier", input_order: 0 },
          { evidence_version_id: jb!.product_version_id!, input_role: "later", input_order: 1 },
        ],
      });
      return processingApi.queueJob(exp.experiment_id);
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] }); onDone(); },
  });

  const pick = (value: string, set: (v: string) => void, label: string) => (
    <label className="form-label">
      {label}
      <select className="form-select" value={value} onChange={(e) => set(e.target.value)}>
        <option value="">— select an NDVI result —</option>
        {products.map((j) => (
          <option key={j.job_id} value={j.job_id}>{j.experiment_name} · {new Date(j.finished_at!).toLocaleDateString()}</option>
        ))}
      </select>
    </label>
  );

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (verdict?.quantitative.allowed) mutation.mutate(); }}
      style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}
    >
      <h3 style={{ margin: "0 0 14px", fontSize: 14, fontWeight: 700 }}>Compare two NDVI results</h3>
      {products.length < 2 && (
        <p style={{ fontSize: 12, color: "var(--text-muted)" }}>Two finished NDVI results over the same area are needed.</p>
      )}
      <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 12 }}>
        {pick(a, setA, "First result")}
        {pick(b, setB, "Second result")}
      </div>
      {a && a === b && <p style={{ fontSize: 12, color: "#92400E" }}>Pick two different results.</p>}
      {verdictError && <div className="error-box" style={{ marginBottom: 10 }}>{String(verdictError)}</div>}
      {verdict && (
        <div role="status" style={{ marginBottom: 12, padding: 10, fontSize: 12, borderRadius: 4, border: "1px solid var(--border)", background: "var(--surface-bg)", lineHeight: 1.6 }}>
          {verdict.quantitative.allowed ? (
            <span style={{ fontWeight: 600 }}>Numeric difference allowed: same quantity, method, grid and area.</span>
          ) : (
            <>
              <span style={{ fontWeight: 600, color: "#92400E" }}>Numeric difference refused:</span>
              <ul style={{ margin: "4px 0 0 18px", padding: 0 }}>
                {verdict.quantitative.reasons.map((r) => <li key={r}>{r}</li>)}
              </ul>
            </>
          )}
          <div style={{ color: "var(--text-secondary)" }}>Visual comparison is always possible: {verdict.visual.how}.</div>
          {verdict.quantitative.allowed && (
            <div style={{ color: "var(--text-secondary)" }}>
              Computes later − earlier over pixels valid on both dates inside the area; the server decides which is earlier from
              each scene's acquisition time. Missing area is reported per date, never as 0. Not validated by a scientific reviewer.
            </div>
          )}
        </div>
      )}
      {mutation.error && <div className="error-box" style={{ marginBottom: 10 }}>{String(mutation.error)}</div>}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !verdict?.quantitative.allowed}>
          {mutation.isPending ? "Submitting…" : "Compute difference"}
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
  const [comparing, setComparing] = useState(false);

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
      ) : comparing ? (
        <CompareProductsForm investigationId={investigationId} jobs={jobs ?? []} onDone={() => setComparing(false)} />
      ) : (
        <div style={{ marginBottom: 16 }}>
          <button className="btn-primary" onClick={() => setSubmitting(true)}>+ Compute NDVI</button>
          <button className="btn-primary" style={{ marginLeft: 8 }} onClick={() => setComparing(true)}>+ Compare two NDVI results</button>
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

export function ManifestSummary({ m }: { m: Manifest }) {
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
