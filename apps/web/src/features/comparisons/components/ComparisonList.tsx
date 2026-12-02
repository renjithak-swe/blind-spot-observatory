import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { comparisonsApi, type ComparisonSummary } from "../api";
import { SuitabilityBadge } from "../../../shared/components/SuitabilityBadge";
import { Spinner } from "../../../shared/components/Spinner";
import { DisagreementList } from "./DisagreementList";
import { CreateComparisonForm } from "./CreateComparisonForm";

function ComparisonItem({ item }: { item: ComparisonSummary }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="card">
      <div className="comparison-header">
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <SuitabilityBadge value={item.suitability} />
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{new Date(item.created_at).toLocaleDateString()}</span>
          </div>
          <p style={{ margin: 0, fontSize: 14, color: "var(--text-primary)" }}>{item.purpose}</p>
        </div>
        <button
          onClick={() => setExpanded((x) => !x)}
          style={{ background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "4px 10px", cursor: "pointer", fontSize: 12, color: "var(--text-secondary)", flexShrink: 0 }}
          aria-expanded={expanded}
        >
          {expanded ? "Collapse" : "Disagreements"}
        </button>
      </div>
      {expanded && (
        <div style={{ marginTop: 16 }}>
          <DisagreementList assessmentId={item.id} />
        </div>
      )}
    </div>
  );
}

export function ComparisonList({ investigationId }: { investigationId: string }) {
  const [creating, setCreating] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["comparisons", investigationId],
    queryFn: () => comparisonsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading comparisons…" />;
  if (error) return <div className="error-box">{String(error)}</div>;

  return (
    <div>
      {creating ? (
        <CreateComparisonForm investigationId={investigationId} onCancel={() => setCreating(false)} />
      ) : (
        <div style={{ marginBottom: 16 }}>
          <button className="btn-primary" onClick={() => setCreating(true)}>
            + New assessment
          </button>
          <span style={{ marginLeft: 10, fontSize: 12, color: "var(--text-muted)" }}>
            Compatibility is assessed relative to a declared purpose — not general quality.
          </span>
        </div>
      )}

      {!data?.length && !creating && (
        <div className="empty-state"><p>No comparison assessments yet. Use the button above to record one.</p></div>
      )}

      {data?.map((item) => <ComparisonItem key={item.id} item={item} />)}
    </div>
  );
}
