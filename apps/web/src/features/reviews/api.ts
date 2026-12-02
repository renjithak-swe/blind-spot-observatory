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

  submit: (contributionId: string, body: { reviewer_role: string; outcome: string; rationale: string }) =>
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
