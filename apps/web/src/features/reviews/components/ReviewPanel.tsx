import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { reviewsApi } from "../api";
import { Spinner } from "../../../shared/components/Spinner";

const OUTCOMES = ["ACCEPTED", "NEEDS_REVISION", "REJECTED", "DISPUTED", "RESTRICTED"];
const WITHDRAWAL_REASONS = [
  "CONSENT_WITHDRAWN", "PERSONAL_DATA", "INCORRECT_DATA",
  "RIGHTS_CONFLICT", "SAFETY_CONCERN", "OTHER",
];
const STEWARDSHIP_DECISIONS = ["REDACT", "RESTRICT", "DELETE", "DEFER", "REJECT_REQUEST"];
const STATUSES = [
  "DRAFT", "SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "NEEDS_REVISION",
  "REJECTED", "RESTRICTED", "WITHDRAWAL_REQUESTED", "WITHDRAWN", "PARTIALLY_WITHDRAWN",
];

const OUTCOME_STYLE: Record<string, React.CSSProperties> = {
  ACCEPTED:       { color: "#065F46", background: "#F0FDF4", border: "1px solid #BBF7D0" },
  NEEDS_REVISION: { color: "#92400E", background: "#FEF3C7", border: "1px solid #FDE68A" },
  REJECTED:       { color: "#991B1B", background: "#FEF2F2", border: "1px solid #FECACA" },
  DISPUTED:       { color: "#7E22CE", background: "#FAF5FF", border: "1px solid #E9D5FF" },
  RESTRICTED:     { color: "#374151", background: "#F3F4F6", border: "1px solid #E5E7EB" },
};

function outcomePill(outcome: string) {
  return {
    ...OUTCOME_STYLE[outcome] ?? {},
    fontSize: 11,
    fontWeight: 700,
    padding: "2px 7px",
    borderRadius: 4,
    display: "inline-block",
  };
}

function ReviewHistory({ contributionId, open }: { contributionId: string; open: boolean }) {
  const { data, isLoading } = useQuery({
    queryKey: ["reviews", contributionId],
    queryFn: () => reviewsApi.list(contributionId),
    enabled: open,
  });

  if (!open) return null;
  if (isLoading) return <Spinner label="Loading reviews…" />;

  if (!data?.length) {
    return <p style={{ fontSize: 12, color: "var(--text-muted)", margin: "8px 0 0" }}>No reviews recorded yet.</p>;
  }

  return (
    <div style={{ marginTop: 8 }}>
      {data.map((r) => (
        <div key={r.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
          <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
            <span style={outcomePill(r.outcome)}>{r.outcome}</span>
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.reviewer_role}</span>
            <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: "auto", fontFamily: "var(--font-mono)" }}>
              {new Date(r.reviewed_at).toLocaleString()}
            </span>
          </div>
          <p style={{ margin: 0, fontSize: 13, color: "var(--text-primary)" }}>{r.rationale}</p>
        </div>
      ))}
    </div>
  );
}

function SubmitReviewForm({ contributionId, onDone }: { contributionId: string; onDone: () => void }) {
  const qc = useQueryClient();
  const [role, setRole] = useState("");
  const [outcome, setOutcome] = useState("ACCEPTED");
  const [rationale, setRationale] = useState("");

  const mutation = useMutation({
    mutationFn: () => reviewsApi.submit(contributionId, { reviewer_role: role.trim(), outcome, rationale: rationale.trim() }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["reviews", contributionId] });
      qc.invalidateQueries({ queryKey: ["contributions"] });
      onDone();
    },
  });

  const canSubmit = role.trim() && rationale.trim();

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ marginTop: 10, padding: 12, background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)" }}
    >
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 8 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Reviewer role
          <input className="form-input" value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g. domain-expert, steward" required />
        </label>
        <label className="form-label" style={{ margin: 0 }}>
          Outcome
          <select className="form-select" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
            {OUTCOMES.map((o) => <option key={o} value={o}>{o}</option>)}
          </select>
        </label>
      </div>
      <label className="form-label" style={{ margin: "0 0 8px" }}>
        Rationale
        <textarea className="form-textarea" value={rationale} onChange={(e) => setRationale(e.target.value)} rows={2} required placeholder="State the basis for this outcome. Speculative content is not automatically rejected for being speculative." />
      </label>
      {mutation.error && <div className="error-box" style={{ marginBottom: 8 }}>{String(mutation.error)}</div>}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !canSubmit} style={{ fontSize: 12, padding: "5px 12px" }}>
          {mutation.isPending ? "Submitting…" : "Submit review"}
        </button>
        <button type="button" onClick={onDone} style={{ fontSize: 12, padding: "5px 10px", background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function StatusSection({ contributionId }: { contributionId: string }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [status, setStatus] = useState("SUBMITTED");

  const mutation = useMutation({
    mutationFn: () => reviewsApi.updateStatus(contributionId, status),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["contributions"] });
      setEditing(false);
    },
  });

  if (!editing) {
    return (
      <button
        onClick={() => setEditing(true)}
        style={{ fontSize: 12, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "3px 8px", cursor: "pointer", color: "var(--text-secondary)", marginTop: 4 }}
      >
        Update status
      </button>
    );
  }

  return (
    <div style={{ display: "flex", gap: 6, alignItems: "center", marginTop: 6, flexWrap: "wrap" }}>
      <select className="form-select" value={status} onChange={(e) => setStatus(e.target.value)} style={{ width: "auto" }}>
        {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
      </select>
      <button className="btn-primary" onClick={() => mutation.mutate()} disabled={mutation.isPending} style={{ fontSize: 12, padding: "5px 10px" }}>
        {mutation.isPending ? "Saving…" : "Save"}
      </button>
      <button onClick={() => setEditing(false)} style={{ fontSize: 12, background: "none", border: "none", cursor: "pointer", color: "var(--text-secondary)" }}>cancel</button>
    </div>
  );
}

function WithdrawalSection({ contributionId }: { contributionId: string }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [notes, setNotes] = useState("");
  const [withdrawalId, setWithdrawalId] = useState<string | null>(null);

  const requestMutation = useMutation({
    mutationFn: () => reviewsApi.requestWithdrawal(contributionId, {
      reason_category: reason || undefined,
      notes: notes || undefined,
    }),
    onSuccess: (data) => {
      setWithdrawalId(data.withdrawal_id);
      qc.invalidateQueries({ queryKey: ["contributions"] });
      setOpen(false);
    },
  });

  const { data: withdrawal } = useQuery({
    queryKey: ["withdrawal", withdrawalId],
    queryFn: () => reviewsApi.getWithdrawal(withdrawalId!),
    enabled: !!withdrawalId,
  });

  const decisionMutation = useMutation({
    mutationFn: (body: { stewardship_decision: string; containment_status: string; notes?: string }) =>
      reviewsApi.recordDecision(withdrawalId!, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["withdrawal", withdrawalId] });
      qc.invalidateQueries({ queryKey: ["contributions"] });
    },
  });

  const [decision, setDecision] = useState("DEFER");
  const [containment, setContainment] = useState("PENDING");

  return (
    <div style={{ marginTop: 10 }}>
      {!withdrawalId ? (
        <>
          <button
            onClick={() => setOpen((v) => !v)}
            style={{ fontSize: 12, background: "none", border: "1px solid #FECACA", borderRadius: 4, padding: "3px 8px", cursor: "pointer", color: "#991B1B" }}
          >
            {open ? "Cancel" : "Request withdrawal"}
          </button>
          {open && (
            <div style={{ marginTop: 8, padding: 10, background: "#FEF2F2", border: "1px solid #FECACA", borderRadius: 4 }}>
              <p style={{ margin: "0 0 8px", fontSize: 12, color: "#7F1D1D" }}>
                Withdrawal is a governance workflow — not immediate deletion. The steward reviews dependencies before acting.
              </p>
              <label className="form-label" style={{ margin: "0 0 6px" }}>
                Reason category
                <select className="form-select" value={reason} onChange={(e) => setReason(e.target.value)}>
                  <option value="">— optional —</option>
                  {WITHDRAWAL_REASONS.map((r) => <option key={r} value={r}>{r}</option>)}
                </select>
              </label>
              <label className="form-label" style={{ margin: "0 0 8px" }}>
                Notes
                <textarea className="form-textarea" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} placeholder="Optional context for the steward" />
              </label>
              {requestMutation.error && (
                <div className="error-box" style={{ marginBottom: 8 }}>
                  {String(requestMutation.error).includes("409") ? "A pending withdrawal request already exists." : String(requestMutation.error)}
                </div>
              )}
              <button className="btn-primary" onClick={() => requestMutation.mutate()} disabled={requestMutation.isPending} style={{ fontSize: 12, padding: "5px 10px", background: "#991B1B" }}>
                {requestMutation.isPending ? "Submitting…" : "Submit withdrawal request"}
              </button>
            </div>
          )}
        </>
      ) : (
        <div style={{ marginTop: 8, padding: 10, background: "var(--surface-bg)", border: "1px solid var(--border)", borderRadius: 4 }}>
          {withdrawal ? (
            <>
              <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6 }}>
                <span style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", color: "var(--text-secondary)" }}>Withdrawal</span>
                <span style={{ fontSize: 11, background: "#FEF3C7", color: "#92400E", border: "1px solid #FDE68A", borderRadius: 4, padding: "1px 6px" }}>
                  {withdrawal.containment_status}
                </span>
                {withdrawal.stewardship_decision && (
                  <span style={{ fontSize: 11, background: "#F3F4F6", color: "#374151", border: "1px solid #E5E7EB", borderRadius: 4, padding: "1px 6px" }}>
                    {withdrawal.stewardship_decision}
                  </span>
                )}
                <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: "auto" }}>
                  {withdrawal.dependency_count} dependencies
                </span>
              </div>
              {withdrawal.reason_category && <p style={{ margin: "0 0 4px", fontSize: 12 }}>{withdrawal.reason_category}</p>}
              {!withdrawal.stewardship_decision && (
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 8 }}>
                  <select className="form-select" value={decision} onChange={(e) => setDecision(e.target.value)} style={{ width: "auto" }}>
                    {STEWARDSHIP_DECISIONS.map((d) => <option key={d} value={d}>{d}</option>)}
                  </select>
                  <select className="form-select" value={containment} onChange={(e) => setContainment(e.target.value)} style={{ width: "auto" }}>
                    {["PENDING", "CONTAINED", "PARTIALLY_CONTAINED", "FAILED"].map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <button className="btn-primary" onClick={() => decisionMutation.mutate({ stewardship_decision: decision, containment_status: containment })} disabled={decisionMutation.isPending} style={{ fontSize: 12, padding: "5px 10px" }}>
                    {decisionMutation.isPending ? "Saving…" : "Record decision"}
                  </button>
                </div>
              )}
            </>
          ) : (
            <Spinner label="Loading withdrawal…" />
          )}
        </div>
      )}
    </div>
  );
}

export function ReviewPanel({ contributionId }: { contributionId: string }) {
  const [open, setOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  return (
    <div style={{ marginTop: 10, borderTop: "1px dashed var(--border)", paddingTop: 8 }}>
      <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <button
          onClick={() => { setOpen((v) => !v); setSubmitting(false); }}
          style={{ fontSize: 11, background: "none", border: "none", cursor: "pointer", color: "var(--text-secondary)", padding: 0 }}
          aria-expanded={open}
        >
          {open ? "▾" : "▸"} Review history
        </button>
        {open && !submitting && (
          <button
            onClick={() => setSubmitting(true)}
            style={{ fontSize: 11, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "2px 8px", cursor: "pointer", color: "var(--text-secondary)" }}
          >
            + Submit review
          </button>
        )}
      </div>

      {open && (
        <>
          <ReviewHistory contributionId={contributionId} open={open} />
          {submitting && <SubmitReviewForm contributionId={contributionId} onDone={() => setSubmitting(false)} />}
          <div style={{ marginTop: 10, display: "flex", gap: 8, flexWrap: "wrap" }}>
            <StatusSection contributionId={contributionId} />
            <WithdrawalSection contributionId={contributionId} />
          </div>
        </>
      )}
    </div>
  );
}
