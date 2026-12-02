import { apiFetch } from "../../shared/api/client";

export interface EvidenceDetail {
  id: string;
  title: string;
  description: string | null;
  evidence_kind: string;
  epistemic_class: string;
  source_external_source_id: string | null;
  created_at: string;
}

export interface EvidenceVersionSummary {
  id: string;
  evidence_id: string;
  version_number: number;
  created_at: string;
}

export interface SensorPassport {
  evidence_version_id: string;
  platform: string | null;
  instrument: string | null;
  acquisition_date: string | null;
  acquisition_start: string | null;
  acquisition_end: string | null;
  cloud_cover_percent: number | null;
  gsd_metres: number | null;
  crs: string | null;
  collection: string | null;
  item_id: string | null;
  processing_level: string | null;
  bands: Array<{ name: string; common_name: string | null; gsd_metres: number | null }>;
  assets: Array<{ key: string; title: string | null; type: string | null; roles: string[] }>;
  effective_resolution_metres: string;
}

export interface RegisterEvidenceRequest {
  provider: string;
  collection: string;
  provider_item_id: string;
  notes?: string;
}

export interface RegisterEvidenceResponse {
  evidence_id: string;
  evidence_version_id: string;
  version_number: number;
  was_new_version: boolean;
}

export const evidenceApi = {
  get: (id: string) => apiFetch<EvidenceDetail>(`/api/v1/evidence/${id}`),
  versions: (id: string) => apiFetch<EvidenceVersionSummary[]>(`/api/v1/evidence/${id}/versions`),
  passport: (versionId: string) => apiFetch<SensorPassport>(`/api/v1/evidence-versions/${versionId}/sensor-passport`),
  register: (investigationId: string, body: RegisterEvidenceRequest) =>
    apiFetch<RegisterEvidenceResponse>(`/api/v1/investigations/${investigationId}/evidence`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
