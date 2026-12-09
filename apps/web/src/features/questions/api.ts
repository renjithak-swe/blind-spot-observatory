import { apiFetch } from "../../shared/api/client";

export interface Requirements { place?: string | null; time?: string | null; observable_property?: string | null; scale?: string | null; missing_evidence?: string[] }
export type Pathway = "remote_sensing" | "field_measurement" | "ecological" | "situated" | "creative";
export interface MethodEntry {
  id: string; kind: "measurement" | "ecological_survey" | "situated" | "creative"; label: string; observable_properties: string[];
  mechanism: string; spatial_support: string; temporal_support: string; preconditions: string[]; limitations: string[];
  supported_inference: string[]; unsupported_inference: string[]; evidence_requirements: string[]; references: string[]; availability: string;
  pathway: Pathway; rationale?: Array<{ signal: string; basis: "computed" | "user_stated"; text: string }>;
}
export interface WaysOfKnowing {
  registry: { version: string; digest: string; validation_status: string; validation_note: string };
  observable_property: string | null; properties: Record<string, string>;
  inputs: { evidence_count: number; spatial_missingness_assessments: number | null; used: string[]; not_used: string[] };
  all_methods: MethodEntry[];
  grounding: "general" | "investigation"; suggested_properties: string[];
  signals: Array<{ id: string; label: string; state: "present" | "absent" | "unknown"; basis: "computed" | "user_stated" | "none"; detail: string }>;
  signal_policy: { id: string; status: string; threshold_share: number; note: string };
  existing_evidence: Array<{ id: string; title: string; evidence_kind: string; epistemic_class: string }>;
  potentially_relevant_datasets: MethodEntry[]; complementary_methods_not_connected: MethodEntry[];
  needs_fieldwork: MethodEntry[]; collaboration_opportunities: MethodEntry[]; unresolved: string[];
}

export const questionsApi = {
  publicWaysOfKnowing: (property: string | null) =>
    apiFetch<WaysOfKnowing>(`/api/v1/ways-of-knowing${property ? `?observable_property=${encodeURIComponent(property)}` : ""}`),
  waysOfKnowing: (id: string, property: string | null) =>
    apiFetch<WaysOfKnowing>(`/api/v1/investigations/${id}/ways-of-knowing${property ? `?observable_property=${encodeURIComponent(property)}` : ""}`),
  addVersion: (id: string, question_text: string, requirements: Requirements) =>
    apiFetch<{ question_id: string; version_number: number }>(`/api/v1/investigations/${id}/questions`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question_text, requirements }),
    }),
};
