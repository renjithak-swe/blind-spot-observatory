import { apiFetch } from "../../shared/api/client";

export interface ComparisonSummary {
  id: string;
  purpose: string;
  suitability: string;
  created_at: string;
}

export interface DisagreementSummary {
  id: string;
  disagreement_type: string;
  status: string;
  interpretation: string | null;
  created_at: string;
}

export interface DisagreementDetail extends DisagreementSummary {
  comparison_assessment_id: string;
  metric_results: Record<string, unknown>;
  spatial_difference_uri: string | null;
  updated_at: string;
  claim_links: Array<{ claim_id: string; relationship_type: string; rationale: string | null }>;
}

export interface CreateComparisonRequest {
  investigation_id: string;
  purpose: string;
  suitability: string;
  rationale: string;
  temporal_assessment: Record<string, unknown>;
  spatial_assessment: Record<string, unknown>;
  spectral_assessment: Record<string, unknown>;
  processing_assessment: Record<string, unknown>;
  quality_assessment: Record<string, unknown>;
  measurement_support_assessment?: Record<string, unknown>;
  assessment_method?: string;
  inputs: Array<{ evidence_version_id: string; input_role?: string }>;
}

export const comparisonsApi = {
  list: (invId: string) => apiFetch<ComparisonSummary[]>(`/api/v1/investigations/${invId}/comparison-assessments`),
  create: (body: CreateComparisonRequest) =>
    apiFetch<{ assessment_id: string }>("/api/v1/comparison-assessments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  disagreements: (caId: string) => apiFetch<DisagreementSummary[]>(`/api/v1/comparison-assessments/${caId}/disagreements`),
  disagreement: (disId: string) => apiFetch<DisagreementDetail>(`/api/v1/disagreements/${disId}`),
};
