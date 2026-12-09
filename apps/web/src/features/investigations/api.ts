import { apiFetch } from "../../shared/api/client";

export interface InvestigationSummary {
  id: string;
  slug: string;
  title: string;
  status: string;
  created_at: string;
  primary_question?: string | null;
}

export interface InvestigationDetail extends InvestigationSummary {
  updated_at: string;
  questions: Array<{ id: string; question_text: string; created_at: string }>;
  aoi: { id: string; version_number: number; geometry_type: string | null; geometry_geojson: string | null } | null;
}

export interface EvidenceSummary {
  id: string;
  title: string;
  evidence_kind: string;
  epistemic_class: string;
  version_count: number;
}

export interface AlternativeQuestion {
  contribution_id: string;
  alternative_question: string;
  rationale: string | null;
  epistemic_class: string;
  review_state: string;
  status: string;
}

export interface QuestionsResponse {
  original: Array<{ question_id: string; text: string; requirements?: { place?: string | null; time?: string | null; observable_property?: string | null; scale?: string | null; missing_evidence?: string[] } | null; created_at: string }>;
  alternatives: AlternativeQuestion[];
}

export interface CreateInvestigationRequest {
  slug: string;
  title: string;
  questions: string[];
  status?: "DRAFT" | "ACTIVE";
}

export const investigationsApi = {
  list: () => apiFetch<InvestigationSummary[]>("/api/v1/investigations"),
  get: (id: string) => apiFetch<InvestigationDetail>(`/api/v1/investigations/${id}`),
  evidence: (id: string) => apiFetch<EvidenceSummary[]>(`/api/v1/investigations/${id}/evidence`),
  questions: (id: string) => apiFetch<QuestionsResponse>(`/api/v1/investigations/${id}/questions`),
  create: (body: CreateInvestigationRequest) =>
    apiFetch<{ investigation_id: string; created_at: string }>("/api/v1/investigations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  updateStatus: (id: string, status: string) =>
    apiFetch<{ status: string }>(`/api/v1/investigations/${id}/status?status=${encodeURIComponent(status)}`, {
      method: "PATCH",
    }),
  delete: (id: string) =>
    apiFetch<void>(`/api/v1/investigations/${id}`, { method: "DELETE" }),
  setAoi: (id: string, name: string, geojson: object) =>
    apiFetch<{ aoi_id: string; version_number: number }>(`/api/v1/investigations/${id}/aoi`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, geojson }),
    }),
};
