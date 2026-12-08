import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { processingApi, type JobSummary } from "../api";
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
              {manifest ? (() => {
                const m = manifest as { operation?: { name?: string; version?: string }; output?: { crs?: string; shape?: [number, number]; s3_uri?: string; sha256?: string }; inputs?: unknown[]; produced_at?: string };
                return (
                  <div style={{ fontSize: 12, background: "var(--surface-raised)", padding: "10px 12px", borderRadius: 4, border: "1px solid var(--border)" }}>
                    {m.operation && <div style={{ marginBottom: 4 }}><strong>Operation:</strong> {m.operation.name} v{m.operation.version}</div>}
                    {m.produced_at && <div style={{ marginBottom: 4 }}><strong>Produced:</strong> {new Date(m.produced_at).toLocaleString()}</div>}
                    {m.output && (
                      <div style={{ marginBottom: 4 }}>
                        <strong>Output:</strong> {m.output.crs ?? "—"}
                        {m.output.shape && ` · ${m.output.shape[1]}×${m.output.shape[0]} px`}
                      </div>
                    )}
                    {m.inputs && <div style={{ marginBottom: 4 }}><strong>Inputs:</strong> {m.inputs.length}</div>}
                    {m.output?.s3_uri && (
                      <div style={{ fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)", wordBreak: "break-all", marginTop: 4 }}>
                        {m.output.s3_uri}
                      </div>
                    )}
                  </div>
                );
              })() : (
                <Spinner label="Loading manifest…" />
              )}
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
  const [ev1, setEv1] = useState("");
  const [ev1Version, setEv1Version] = useState("");
  const [ev2, setEv2] = useState("");
  const [ev2Version, setEv2Version] = useState("");

  const { data: investigation } = useQuery({
    queryKey: ["investigation", investigationId],
    queryFn: () => investigationsApi.get(investigationId),
  });
  const aoi = investigation?.aoi ?? null;

  const { data: versions1 } = useQuery({
    queryKey: ["evidence-versions", ev1],
    queryFn: () => evidenceApi.versions(ev1),
    enabled: !!ev1,
  });
  const { data: versions2 } = useQuery({
    queryKey: ["evidence-versions", ev2],
    queryFn: () => evidenceApi.versions(ev2),
    enabled: !!ev2,
  });

  const mutation = useMutation({
    mutationFn: async () => {
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId,
        name: name.trim(),
        operation_name: "sentinel2_ndvi",
        operation_version: "1.0.0",
        parameters: {},
        aoi_version_id: aoi!.id,
        inputs: [
          { evidence_version_id: ev1Version, input_role: "NIR_RED", input_order: 0 },
          { evidence_version_id: ev2Version, input_role: "NIR_RED", input_order: 1 },
        ],
      });
      return processingApi.queueJob(exp.experiment_id);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] });
      onDone();
    },
  });

  const canSubmit = name.trim() && ev1Version && ev2Version && ev1Version !== ev2Version && aoi;

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}
    >
      <h3 style={{ margin: "0 0 14px", fontSize: 14, fontWeight: 700 }}>Submit NDVI comparison job</h3>

      <label className="form-label" style={{ marginBottom: 12 }}>
        Job name
        <input className="form-input" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Sentinel-2 vs Landsat NDVI Jan 2024" required autoFocus />
      </label>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 14 }}>
        {([
          { label: "First evidence", ev: ev1, setEv: setEv1, version: ev1Version, setVersion: setEv1Version, versions: versions1 },
          { label: "Second evidence", ev: ev2, setEv: setEv2, version: ev2Version, setVersion: setEv2Version, versions: versions2 },
        ] as const).map(({ label, ev, setEv, version, setVersion, versions }) => (
          <div key={label} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <span style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)" }}>{label}</span>
            <select className="form-select" value={ev} onChange={(e) => { setEv(e.target.value); setVersion(""); }}>
              <option value="">— select evidence —</option>
              {evidenceList?.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
            </select>
            {ev && (
              <select className="form-select" value={version} onChange={(e) => setVersion(e.target.value)}>
                <option value="">— select version —</option>
                {versions?.map((v) => (
                  <option key={v.id} value={v.id}>Version {v.version_number} · {new Date(v.created_at).toLocaleDateString()}</option>
                ))}
              </select>
            )}
          </div>
        ))}
      </div>

      {ev1Version && ev2Version && ev1Version === ev2Version && (
        <p style={{ fontSize: 12, color: "#991B1B", margin: "0 0 10px" }}>Select two different evidence versions.</p>
      )}

      <div style={{ marginBottom: 12, padding: 10, fontSize: 12, color: "var(--text-secondary)", background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)" }}>
        <div style={{ marginBottom: 6, fontWeight: 600, color: "var(--text-primary)" }}>What will run</div>
        <div style={{ lineHeight: 1.6 }}>
          Operation: <code>sentinel2_ndvi v1.0.0</code><br />
          Analysis area: {aoi ? (
            <span style={{ color: "var(--text-primary)" }}>investigation area, version {aoi.version_number}</span>
          ) : (
            <span style={{ color: "#92400E" }}>none set. Set a small investigation area first; the server checks its size.</span>
          )}<br />
          Algorithm: per-pixel NDVI = (B8 − B4) / (B8 + B4) for each input, then computes the signed difference.<br />
          Inputs: {ev1Version && ev2Version ? (
            <span style={{ color: "var(--text-primary)" }}>2 evidence versions selected</span>
          ) : (
            <span style={{ color: "#92400E" }}>{ev1Version || ev2Version ? "1 of 2 versions selected" : "no versions selected yet"}</span>
          )}<br />
          Nodata: pixels with invalid reflectance (outside −0.5 to 1.5) are masked and excluded from the difference product.<br />
          <span style={{ fontWeight: 600, color: "#92400E" }}>SUCCEEDED ≠ scientifically suitable — always review the comparison assessment after the job completes.</span>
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
          <button className="btn-primary" onClick={() => setSubmitting(true)}>+ Submit job</button>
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
