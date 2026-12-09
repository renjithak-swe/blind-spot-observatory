import { apiFetch } from "../../shared/api/client";

export interface ReviewSummary {
  id: string;
  reviewer_role: string;
  outcome: string;
  rationale: string;
  reviewed_at: string;
}

export interface WithdrawalDetail {
  id: string;
  contribution_id: string;
  requested_at: string;
  reason_category: string | null;
  containment_status: string;
  stewardship_decision: string | null;
  completed_at: string | null;
  notes: string | null;
  dependency_count: number;
}

export const reviewsApi = {
  list: (contributionId: string) =>
    apiFetch<ReviewSummary[]>(`/api/v1/contributions/${contributionId}/reviews`),

  submit: (contributionId: string, body: { outcome: string; rationale: string }) =>
    apiFetch<{ review_id: string; reviewed_at: string }>(`/api/v1/contributions/${contributionId}/reviews`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  updateStatus: (contributionId: string, status: string) =>
    apiFetch<{ status: string }>(`/api/v1/contributions/${contributionId}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),

  requestWithdrawal: (contributionId: string, body: { reason_category?: string; notes?: string }) =>
    apiFetch<{ withdrawal_id: string; requested_at: string }>(`/api/v1/contributions/${contributionId}/withdrawal`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  getWithdrawal: (withdrawalId: string) =>
    apiFetch<WithdrawalDetail>(`/api/v1/withdrawals/${withdrawalId}`),

  recordDecision: (withdrawalId: string, body: { stewardship_decision: string; containment_status: string; notes?: string }) =>
    apiFetch<{ withdrawal_id: string; stewardship_decision: string; containment_status: string }>(
      `/api/v1/withdrawals/${withdrawalId}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
    ),
};

export interface MyContribution { id: string; investigation_id: string; investigation_title: string; contribution_type: string; epistemic_class: string; review_state: string; status: string; snippet: string; created_at: string; latest_outcome: string | null; messages: number }
export interface QueueItem { id: string; investigation_id: string; investigation_title: string; contribution_type: string; epistemic_class: string; status: string; snippet: string; created_at: string; reviewer_role: string }
export interface DialogueMessage { id: string; author_role: "CONTRIBUTOR" | "REVIEWER" | "STEWARD"; body: string; created_at: string; mine: boolean }
export interface ContributionRecord { id: string; investigation_id: string; contribution_type: string; epistemic_class: string; review_state: string; status: string; content: { account?: string; text?: string }; created_at: string; current_consent: { attribution_policy: string | null; permitted_audiences: string[]; permitted_purposes: string[]; spatial_precision_policy: string | null } | null }

export const dialogueApi = {
  mine: () => apiFetch<MyContribution[]>("/api/v1/me/contributions"),
  queue: () => apiFetch<QueueItem[]>("/api/v1/review/queue"),
  record: (id: string) => apiFetch<ContributionRecord>(`/api/v1/contributions/${id}`),
  messages: (id: string) => apiFetch<{ your_role: string; messages: DialogueMessage[] }>(`/api/v1/contributions/${id}/dialogue`),
  send: (id: string, body: string) => apiFetch<{ message_id: string }>(`/api/v1/contributions/${id}/dialogue`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ body }) }),
  revisions: (id: string) => apiFetch<Array<{ revision_number: number; content: { account?: string }; created_at?: string }>>(`/api/v1/contributions/${id}/revisions`),
};
