import { useQuery } from "@tanstack/react-query";
import { proposalsApi } from "../api";
import { Spinner } from "../../../shared/components/Spinner";

const STATUS_LABELS: Record<string, string> = {
  PROPOSED: "Proposed",
  UNDER_REVIEW: "Under review",
  ACCEPTED: "Accepted",
  REJECTED: "Rejected",
  DEFERRED: "Deferred",
  COMPLETED: "Completed",
};

export function ProposalList({ investigationId, onBlindSpots }: { investigationId: string; onBlindSpots?: () => void }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["proposals", investigationId],
    queryFn: () => proposalsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading proposals…" />;
  if (error) return <div className="error-box">{String(error)}</div>;
  if (!data?.length) return (
    <div className="empty-state">
      <p>No observation proposals for this investigation yet.</p>
      <p style={{ marginTop: 8, fontSize: 12 }}>
        Proposals describe alternative or additional observations that could address a knowledge gap.
        Accepted status means the proposal was reviewed — not that fieldwork is complete.
      </p>
    </div>
  );

  return (
    <div>
      {data.map((p) => (
        <div key={p.id} className="card">
          <div style={{ display: "flex", alignItems: "flex-start", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
            <span className={`badge badge-status-${p.status.toLowerCase().replace(/_/g, "-")}`}>
              {STATUS_LABELS[p.status] ?? p.status}
            </span>
            {p.proposed_method?.is_exploratory && (
              <span className="kind-pill" title="No established protocol — exploratory proposal">
                Exploratory
              </span>
            )}
            <span className="kind-pill">{p.proposed_method?.type ?? "—"}</span>
            {p.originating_limitation_id && (
              onBlindSpots ? (
                <button
                  type="button"
                  onClick={onBlindSpots}
                  style={{ fontSize: 11, padding: "2px 7px", borderRadius: 4, background: "#F5F3FF", border: "1px solid #DDD6FE", color: "#6D28D9", cursor: "pointer" }}
                >
                  ↑ View limitation →
                </button>
              ) : (
                <span style={{ fontSize: 11, padding: "2px 7px", borderRadius: 4, background: "#F5F3FF", border: "1px solid #DDD6FE", color: "#6D28D9" }}>
                  ↑ Addresses limitation
                </span>
              )
            )}
          </div>

          <p style={{ margin: "0 0 8px", fontSize: 14, lineHeight: 1.5 }}>{p.question}</p>

          {(p.proposed_frequency || p.proposed_duration) && (
            <div style={{ fontSize: 12, color: "var(--text-secondary)", display: "flex", gap: 12 }}>
              {p.proposed_frequency && <span>Frequency: {p.proposed_frequency}</span>}
              {p.proposed_duration && <span>Duration: {p.proposed_duration}</span>}
            </div>
          )}

          <div style={{ marginTop: 6, fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
            {new Date(p.created_at).toLocaleDateString()}
          </div>
        </div>
      ))}
    </div>
  );
}
