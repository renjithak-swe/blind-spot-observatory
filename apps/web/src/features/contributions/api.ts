import { apiFetch } from "../../shared/api/client";

export interface ConsentIn {
  permitted_purposes: string[];
  permitted_audiences: string[];
  redistribution_allowed?: boolean;
  derivative_use_allowed?: boolean;
  ai_processing_allowed?: boolean;
}

export interface CreateContributionRequest {
  investigation_id: string;
  contribution_type: string;
  epistemic_class: string;
  content: Record<string, unknown>;
  consent: ConsentIn;
}

export interface ContributionSummary {
  id: string;
  contribution_type: string;
  epistemic_class: string;
  review_state: string;
  status: string;
  content?: Record<string, unknown>;
  created_at: string;
  current_consent: {
    version_number: number;
    ai_processing_allowed: boolean;
    redistribution_allowed: boolean;
    derivative_use_allowed: boolean;
    permitted_purposes: string[];
  } | null;
}

export const contributionsApi = {
  list: (invId: string) =>
    apiFetch<ContributionSummary[]>(`/api/v1/investigations/${invId}/contributions`),

  create: (body: CreateContributionRequest) =>
    apiFetch<{ contribution_id: string }>("/api/v1/contributions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
