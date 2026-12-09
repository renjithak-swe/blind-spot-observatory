import { useQuery } from "@tanstack/react-query";
import { claimsApi } from "../api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";
import { Spinner } from "../../../shared/components/Spinner";
import { ProvenanceTrace } from "./ProvenanceTrace";

export function ClaimList({ investigationId }: { investigationId: string }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["claims", investigationId],
    queryFn: () => claimsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading claims…" />;
  if (error) return <div className="error-box">{String(error)}</div>;
  if (!data?.length) return (
    <div className="empty-state">
      <p>No claims recorded for this investigation yet.</p>
      <p style={{ marginTop: 8, fontSize: 12 }}>Claims are propositions supported, challenged or qualified by evidence. A steward can record a claim once supporting evidence has been registered.</p>
    </div>
  );

  return (
    <div>
      {data.map((claim) => (
        <div key={claim.id} className="card">
          <div style={{ display: "flex", alignItems: "flex-start", gap: 8, marginBottom: 8, flexWrap: "wrap" }}>
            <EpistemicBadge value={claim.epistemic_class} />
            {claim.review_state && (
              <span className={`badge badge-status-${claim.review_state.toLowerCase().replace(/_/g, "-")}`} style={{ fontSize: 10, padding: "2px 6px" }}>
                {claim.review_state}
              </span>
            )}
            {claim.status && (
              <span style={{ fontSize: 10, padding: "2px 6px", background: "var(--surface-raised)", border: "1px solid var(--border)", borderRadius: 4 }}>
                {claim.status}
              </span>
            )}
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{new Date(claim.created_at).toLocaleDateString()}</span>
          </div>
          <p className="claim-statement">{claim.statement}</p>
          {(claim.evidence_links?.length ?? 0) > 0 && (
            <div style={{ marginTop: 8 }}>
              <span style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)" }}>
                Evidence links ({claim.evidence_links!.length})
              </span>
              {claim.evidence_links!.map((lnk, i) => (
                <div key={i} style={{ display: "flex", justifyContent: "space-between", padding: "4px 0", fontSize: 12, color: "var(--text-secondary)" }}>
                  <span className="kind-pill">{lnk.relationship_type}</span>
                  {lnk.rationale && <span style={{ maxWidth: "70%", textAlign: "right" }}>{lnk.rationale}</span>}
                </div>
              ))}
            </div>
          )}
          <ProvenanceTrace claimId={claim.id} />
        </div>
      ))}
    </div>
  );
}
