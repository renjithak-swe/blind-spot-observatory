import { apiFetch } from "../../shared/api/client";

export interface ClaimSummary {
  id: string;
  statement: string;
  epistemic_class: string;
  review_state?: string;
  status?: string;
  scope_description?: string | null;
  created_at: string;
  evidence_links?: Array<{ evidence_version_id: string; relationship_type: string; rationale: string | null }>;
}

export const claimsApi = {
  list: (invId: string) => apiFetch<ClaimSummary[]>(`/api/v1/investigations/${invId}/claims`),
};
