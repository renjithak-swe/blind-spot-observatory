import { apiFetch } from "../../shared/api/client";

export interface AnnotationSummary {
  id: string;
  annotation_type: string;
  epistemic_class: string;
  description: string;
  has_geometry: boolean;
  geometry_geojson: string | null;
  temporal_start: string | null;
  temporal_end: string | null;
  evidence_version_id: string | null;
  created_at: string;
}

export interface CreateAnnotationRequest {
  annotation_type: string;
  epistemic_class: string;
  description: string;
  geometry_geojson?: Record<string, unknown>;
  temporal_start?: string;
  temporal_end?: string;
  evidence_version_id?: string;
}

export const annotationsApi = {
  list: (investigationId: string) =>
    apiFetch<AnnotationSummary[]>(`/api/v1/investigations/${investigationId}/annotations`),

  create: (investigationId: string, body: CreateAnnotationRequest) =>
    apiFetch<{ annotation_id: string; created_at: string }>(
      `/api/v1/investigations/${investigationId}/annotations`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
    ),
};
