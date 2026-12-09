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

// Mirrors apps/api/src/bso/modules/evidence/passport.py build_passport (camelCase, status per value).
export interface MetaField<T = unknown> { value: T | null; status: "REPORTED" | "DERIVED" | "UNKNOWN" | string; source: string }

export interface SensorPassport {
  evidenceVersionId: string;
  evidenceId: string;
  versionNumber: number;
  acquisition: { platform: MetaField; instrument: MetaField; acquisitionDatetime: MetaField<string> };
  quality: { sceneCloudCoverPercent: MetaField<number> };
  processingBaseline: MetaField<string>;
  acquisitionKey: MetaField<string>;
  licence: { identifier: MetaField<string>; url: MetaField<string>; retrievedAt: string | null; note: string | null };
  bands: Array<{
    assetKey: string; bandName: MetaField<string>; commonName: MetaField<string>;
    nativeGridSpacingMetres: MetaField<number>; effectiveResolutionMetres: MetaField<number>;
    representation: { scale: MetaField<number>; offset: MetaField<number>; nodata: MetaField<number>; dataType: MetaField<string> };
  }>;
  stacExtensions: string[];
  // Candidate passports (discovery/passport) are not registered: null ids, registered false, a note.
  provenance: { snapshotId: string | null; snapshotChecksum: string | null; retrievedAt: string; registered?: boolean; note?: string };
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
  candidatePassport: (provider: string, collection: string, itemId: string) => apiFetch<SensorPassport>("/api/v1/discovery/passport", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider, collection, item_id: itemId }),
  }),
  register: (investigationId: string, body: RegisterEvidenceRequest) =>
    apiFetch<RegisterEvidenceResponse>(`/api/v1/investigations/${investigationId}/evidence`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
