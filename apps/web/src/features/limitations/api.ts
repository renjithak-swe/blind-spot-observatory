import { apiFetch } from "../../shared/api/client";

export interface LimitationSummary {
  id: string;
  limitation_type: string;
  category: string;
  description: string;
  temporal_start: string | null;
  temporal_end: string | null;
  detectability_assessment: string | null;
  assessment_method: string | null;
  origin_source: string | null;
  affected_area_geojson: string | null;
  created_at: string;
}

export interface CreateLimitationRequest {
  limitation_type: string;
  category: string;
  description: string;
  investigation_id?: string;
  detectability_assessment?: string;
  assessment_method?: string;
  temporal_start?: string;
  temporal_end?: string;
  origin_source?: string;
}

export interface EvidenceLinkSummary {
  evidence_version_id: string;
  evidence_title: string;
  version_number: number;
  rationale: string | null;
}

export const limitationsApi = {
  listForInvestigation: (investigationId: string) =>
    apiFetch<LimitationSummary[]>(`/api/v1/investigations/${investigationId}/limitations`),

  listForVersion: (versionId: string) =>
    apiFetch<Array<{ limitation_id: string; limitation_type: string; category: string; description: string; rationale: string | null }>>(
      `/api/v1/evidence-versions/${versionId}/limitations`,
    ),

  linkedEvidence: (limitationId: string) =>
    apiFetch<EvidenceLinkSummary[]>(`/api/v1/limitations/${limitationId}/evidence-links`),

  create: (body: CreateLimitationRequest) =>
    apiFetch<{ limitation_id: string; created_at: string }>("/api/v1/limitations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  linkToVersion: (limitationId: string, evidenceVersionId: string, rationale?: string) =>
    apiFetch<{ status: string }>(`/api/v1/limitations/${limitationId}/evidence-links`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ evidence_version_id: evidenceVersionId, rationale }),
    }),
};
