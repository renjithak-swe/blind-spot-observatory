import { apiFetch } from "../../../shared/api/client";

export interface AcquisitionNode {
  acquisition_id: string;
  source_properties_summary: Record<string, string> | null;
}

export interface SourceNode {
  external_source_id: string;
  provider_name: string;
  catalogue_name: string;
  provider_item_id: string | null;
}

export interface EvidenceVersionNode {
  evidence_version_id: string;
  evidence_id: string;
  version_number: number;
  acquisition: AcquisitionNode | null;
  source: SourceNode | null;
}

export interface EvidenceLink {
  relationship_type: string;
  rationale: string | null;
  evidence_version: EvidenceVersionNode;
  derived_from: string[];
}

export interface ClaimProvenanceTrace {
  claim_id: string;
  statement: string;
  epistemic_class: string;
  review_state: string;
  evidence_links: EvidenceLink[];
  derived_from: string[];
}

export const provenanceApi = {
  traceClaim: (claimId: string) =>
    apiFetch<ClaimProvenanceTrace>(`/api/v1/provenance/claim/${claimId}`),
};
