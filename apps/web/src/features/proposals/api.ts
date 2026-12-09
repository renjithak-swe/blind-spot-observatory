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

export interface BrowseRow { id: string; investigation_id: string; investigation_title: string; question: string; status: string; theme: string | null; created_at: string; collaborators: number; discussions: number; joined: boolean }
export interface ProposalDetailDto { id: string; investigation_id: string; question: string; status: string; proposed_method: { type?: string; description?: string; theme?: string; is_exploratory?: boolean }; proposed_frequency: string | null; proposed_duration: string | null; equipment_or_source: string | null; validation_requirements: string | null; created_at: string }
export interface Discussion { collaborators: number; joined: boolean; messages: Array<{ id: string; author: string; body: string; created_at: string }> }
const J = { "Content-Type": "application/json" };
export const collabApi = {
  browse: (theme?: string) => apiFetch<BrowseRow[]>(`/api/v1/proposals${theme ? `?theme=${theme}` : ""}`),
  get: (id: string) => apiFetch<ProposalDetailDto>(`/api/v1/proposals/${id}`),
  discussion: (id: string) => apiFetch<Discussion>(`/api/v1/proposals/${id}/discussion`),
  join: (id: string) => apiFetch<unknown>(`/api/v1/proposals/${id}/join`, { method: "POST" }),
  leave: (id: string) => apiFetch<void>(`/api/v1/proposals/${id}/join`, { method: "DELETE" }),
  say: (id: string, body: string) => apiFetch<unknown>(`/api/v1/proposals/${id}/discussion`, { method: "POST", headers: J, body: JSON.stringify({ body }) }),
};
export const THEMES: Array<[string, string]> = [["SOUND_SENSING", "Sound & sensing"], ["ECOLOGY", "Ecology"], ["WATER_QUALITY", "Water"], ["COMMUNITY", "Community"], ["OTHER", "Other"]];
// Plain words for the real statuses; "accepted" never means fieldwork was done (ARCHITECTURE: ACCEPTED is not COMPLETED).
export const STATUS_WORDS: Record<string, string> = { PROPOSED: "Open for discussion", UNDER_REVIEW: "Under review", ACCEPTED: "Accepted for planning (no fieldwork implied)", REJECTED: "Not taken forward", DEFERRED: "Deferred", COMPLETED: "Observation completed" };
