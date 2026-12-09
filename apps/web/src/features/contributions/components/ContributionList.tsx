import { useQuery } from "@tanstack/react-query";
import { contributionsApi } from "../api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";
import { Spinner } from "../../../shared/components/Spinner";
import { ReviewPanel } from "../../reviews/components/ReviewPanel";

const PRIMARY_KEY: Record<string, string> = {
  OBSERVATION: "observation",
  INTERPRETATION: "interpretation",
  CHALLENGE: "alternative_explanation",
  NARRATIVE: "knowledge",
  PROPOSAL: "what_to_observe",
};

const TYPE_LABELS: Record<string, string> = {
  OBSERVATION: "Observation",
  INTERPRETATION: "Interpretation",
  CHALLENGE: "Challenge",
  PROPOSAL: "Proposal",
  NARRATIVE: "Narrative",
};

const REVIEW_STATE_LABELS: Record<string, string> = {
  NOT_REVIEWED: "Not reviewed",
  UNDER_REVIEW: "Under review",
  REVIEWED: "Reviewed",
  DISPUTED: "Disputed",
  WITHDRAWN: "Withdrawn",
};

function TypeBadge({ value }: { value: string }) {
  return (
    <span className="kind-pill" title={`Type: ${value}`}>
      {TYPE_LABELS[value] ?? value}
    </span>
  );
}

function ReviewBadge({ value }: { value: string }) {
  return (
    <span className={`badge badge-status-${value.toLowerCase().replace(/_/g, "-")}`}>
      {REVIEW_STATE_LABELS[value] ?? value}
    </span>
  );
}

export function ContributionList({ investigationId }: { investigationId: string }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["contributions", investigationId],
    queryFn: () => contributionsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading contributions…" />;
  if (error) return <div className="error-box">{String(error)}</div>;
  if (!data?.length) return (
    <div className="empty-state">
      <p>No contributions recorded for this investigation yet.</p>
      <p style={{ marginTop: 8, fontSize: 12 }}>
        Use the form below to submit an observation, interpretation, or challenge.
      </p>
    </div>
  );

  return (
    <div>
      {data.map((c) => (
        <div key={c.id} className="card">
          <div style={{ display: "flex", alignItems: "flex-start", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
            <TypeBadge value={c.contribution_type} />
            <EpistemicBadge value={c.epistemic_class} />
            <ReviewBadge value={c.review_state} />
            <span className={`badge badge-status-${c.status.toLowerCase().replace(/_/g, "-")}`}>
              {c.status}
            </span>
          </div>

          {c.content && PRIMARY_KEY[c.contribution_type] && (
            typeof c.content[PRIMARY_KEY[c.contribution_type]] === "string" ? (
              <p style={{ margin: "6px 0 0", fontSize: 13, color: "var(--text-primary)", whiteSpace: "pre-wrap" }}>
                {c.content[PRIMARY_KEY[c.contribution_type]] as string}
              </p>
            ) : null
          )}

          {c.current_consent && (
            <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginTop: 6, fontSize: 11, color: "var(--text-secondary)" }}>
              {c.current_consent.ai_processing_allowed && (
                <span title="AI processing permitted">AI ✓</span>
              )}
              {c.current_consent.redistribution_allowed && (
                <span title="Redistribution permitted">Redistribute ✓</span>
              )}
              {c.current_consent.derivative_use_allowed && (
                <span title="Derivative use permitted">Derivative ✓</span>
              )}
              <span>Purposes: {c.current_consent.permitted_purposes.join(", ") || "none"}</span>
              <span style={{ marginLeft: "auto", fontFamily: "var(--font-mono)" }}>
                consent v{c.current_consent.version_number}
              </span>
            </div>
          )}

          <div style={{ marginTop: 6, fontSize: 11, color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
            {new Date(c.created_at).toLocaleDateString()}
          </div>
          <ReviewPanel contributionId={c.id} />
        </div>
      ))}
    </div>
  );
}
