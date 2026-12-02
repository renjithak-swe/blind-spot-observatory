import { apiFetch } from "../../shared/api/client";

export interface CreateProposalRequest {
  investigation_id: string;
  question: string;
  target_variables: Record<string, unknown>;
  proposed_method: {
    type: string;
    description: string;
    is_exploratory?: boolean;
  };
  originating_limitation_id?: string;
  proposed_frequency?: string;
  proposed_duration?: string;
  equipment_or_source?: string;
  validation_requirements?: string;
}

export interface ProposalSummary {
  id: string;
  question: string;
  status: string;
  originating_limitation_id: string | null;
  proposed_method: {
    type: string;
    description: string;
    is_exploratory?: boolean;
  };
  proposed_frequency: string | null;
  proposed_duration: string | null;
  created_at: string;
}

export const proposalsApi = {
  list: (invId: string) =>
    apiFetch<ProposalSummary[]>(`/api/v1/investigations/${invId}/proposals`),

  create: (body: CreateProposalRequest) =>
    apiFetch<{ proposal_id: string }>("/api/v1/proposals", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
