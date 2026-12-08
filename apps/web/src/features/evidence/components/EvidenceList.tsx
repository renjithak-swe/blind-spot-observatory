import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { investigationsApi, type EvidenceSummary } from "../../investigations/api";
import { processingApi } from "../../processing/api";
import { evidenceApi } from "../api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";
import { SensorPassport } from "./SensorPassport";
import { Spinner } from "../../../shared/components/Spinner";
import { VersionLimitationsPanel } from "../../limitations/components/VersionLimitationsPanel";

// M04-S4: the provider's own true-colour image of one evidence version, clipped to the
// investigation's area by the worker and shown on the Map tab. A view of the source, not analysis.
function SourcePreviewButton({ investigationId, versionId, label }: { investigationId: string; versionId: string; label: string }) {
  const qc = useQueryClient();
  const { data: inv } = useQuery({ queryKey: ["investigation", investigationId], queryFn: () => investigationsApi.get(investigationId) });
  const preview = useMutation({
    mutationFn: async () => {
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId, name: `Source preview of ${label}`, operation_name: "source_preview",
        operation_version: "1.0.0", parameters: {}, aoi_version_id: inv!.aoi!.id,
        inputs: [{ evidence_version_id: versionId, input_role: "scene", input_order: 0 }],
      });
      return processingApi.queueJob(exp.experiment_id);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] }),
  });
  // Follow the job to its end: a preview that cannot be made (e.g. a provider whose true-colour
  // asset is not fetchable) must say so, not stay "queued" forever.
  const jobId = preview.data?.job_id;
  const { data: job } = useQuery({
    queryKey: ["processing-job", jobId],
    queryFn: () => processingApi.getJob(jobId!),
    enabled: !!jobId,
    refetchInterval: (q) => (["SUCCEEDED", "FAILED", "CANCELLED"].includes(q.state.data?.status ?? "") ? false : 3000),
  });
  if (!inv?.aoi) return <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Set an area to preview</span>;
  const state = job?.status === "SUCCEEDED" ? "Preview ready (Map tab)"
    : job?.status === "FAILED" ? `Preview not possible: ${job.error_code ?? "failed"}`
    : job?.status === "CANCELLED" ? "Preview cancelled"
    : preview.isSuccess ? "Preview running…" : preview.isPending ? "Queuing…" : "Source preview";
  return (
    <>
      <button onClick={() => preview.mutate()} disabled={preview.isPending || preview.isSuccess}
        style={{ background: "none", border: "none", color: "var(--accent)", cursor: "pointer", fontSize: 12, padding: "2px 6px" }}>
        {state}
      </button>
      {job?.status === "FAILED" && <span role="status" style={{ fontSize: 12, color: "var(--text-secondary)" }}>{job.error_detail ?? ""}</span>}
      {preview.isError && <span role="alert" style={{ fontSize: 12, color: "var(--color-error, #b91c1c)" }}>{String(preview.error)}</span>}
    </>
  );
}

function EvidenceItem({ item, investigationId }: { item: EvidenceSummary; investigationId?: string }) {
  const [expanded, setExpanded] = useState(false);
  const [passportVersionId, setPassportVersionId] = useState<string | null>(null);

  const { data: versions } = useQuery({
    queryKey: ["evidence-versions", item.id],
    queryFn: () => evidenceApi.versions(item.id),
    enabled: expanded,
  });

  return (
    <div className="card">
      <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 8 }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <span className="card-title">{item.title}</span>
            <EpistemicBadge value={item.epistemic_class} />
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <span className="kind-pill">{item.evidence_kind.replace(/_/g, " ")}</span>
            <span className="card-meta">{item.version_count} version{item.version_count !== 1 ? "s" : ""}</span>
          </div>
        </div>
        <button
          onClick={() => setExpanded((x) => !x)}
          style={{ background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "4px 10px", cursor: "pointer", fontSize: 12, color: "var(--text-secondary)", flexShrink: 0 }}
          aria-expanded={expanded}
        >
          {expanded ? "Collapse" : "Inspect"}
        </button>
      </div>

      {expanded && (
        <div style={{ marginTop: 16 }}>
          {!versions && <Spinner label="Loading versions…" />}
          {versions && versions.length === 0 && <p style={{ color: "var(--text-muted)", fontSize: 13 }}>No versions recorded.</p>}
          {versions && versions.length > 0 && (
            <div>
              <p style={{ fontSize: 12, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>Versions</p>
              {versions.map((v) => (
                <div key={v.id} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 6, marginBottom: 2 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "6px 0", fontSize: 13 }}>
                    <span>v{v.version_number} <span style={{ fontFamily: "var(--font-mono)", fontSize: 11, color: "var(--text-muted)" }}>{v.id.slice(0, 8)}…</span></span>
                    <button
                      onClick={() => setPassportVersionId(passportVersionId === v.id ? null : v.id)}
                      style={{ background: "none", border: "none", color: "var(--accent)", cursor: "pointer", fontSize: 12, padding: "2px 6px" }}
                    >
                      {passportVersionId === v.id ? "Hide passport" : "Sensor passport"}
                    </button>
                    {investigationId && item.evidence_kind === "SOURCE_OBSERVATION" && (
                      <SourcePreviewButton investigationId={investigationId} versionId={v.id}
                        label={`evidence ${item.title} v${v.version_number}`} />
                    )}
                  </div>
                  <VersionLimitationsPanel versionId={v.id} investigationId={investigationId} />
                </div>
              ))}
              {passportVersionId && (
                <div style={{ marginTop: 16 }}>
                  <SensorPassport versionId={passportVersionId} />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function EvidenceList({ items, onDiscover, investigationId }: { items: EvidenceSummary[]; onDiscover?: () => void; investigationId?: string }) {
  if (items.length === 0) {
    return (
      <div className="empty-state">
        <p>No evidence registered to this investigation yet.</p>
        {onDiscover && (
          <p style={{ marginTop: 8, fontSize: 12 }}>
            <button
              onClick={onDiscover}
              style={{ background: "none", border: "none", color: "var(--accent)", cursor: "pointer", fontWeight: 600, fontSize: 12, padding: 0 }}
            >
              Open the Discover tab →
            </button>
            {" "}to search for and register satellite observations.
          </p>
        )}
      </div>
    );
  }
  return (
    <div className="evidence-grid">
      {items.map((item) => <EvidenceItem key={item.id} item={item} investigationId={investigationId} />)}
    </div>
  );
}
