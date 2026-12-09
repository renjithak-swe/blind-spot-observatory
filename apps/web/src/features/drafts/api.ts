import { apiFetch } from "../../shared/api/client";

export interface ConsentOptions {
  version: string; status: string; note: string; public_publishing_enabled: boolean;
  purposes: Record<string, string>; audiences: Record<string, string>; attribution: Record<string, string>; spatial_precision: Record<string, string>;
}
export interface Consent { permitted_purposes: string[]; permitted_audiences: string[]; attribution_policy: string | null; spatial_precision_policy: string | null }
export interface Draft {
  id: string; investigation_id: string; contribution_type: string; epistemic_class: string; status: string; revision: number;
  content: { account?: string }; consent: Consent | null; ineligible_reasons: string[];
}
export interface Preview {
  status: string; only_you_can_see_this_now: boolean; consent_chosen: boolean;
  audiences: Array<{ audience: string; label: string; visible: boolean; reason: string; sees: { text: boolean; credited_as: string; location: string } | null }>;
}
const json = { "Content-Type": "application/json" };
export const draftsApi = {
  options: () => apiFetch<ConsentOptions>("/api/v1/consent/options"),
  mine: () => apiFetch<Array<{ id: string; investigation_id: string; contribution_type: string; revision: number; updated_at: string }>>("/api/v1/me/contribution-drafts"),
  create: (investigation_id: string, contribution_type: string, epistemic_class: string, content: object) =>
    apiFetch<{ contribution_id: string; revision: number }>("/api/v1/contribution-drafts", { method: "POST", headers: json, body: JSON.stringify({ investigation_id, contribution_type, epistemic_class, content }) }),
  get: (id: string) => apiFetch<Draft>(`/api/v1/contributions/${id}/draft`),
  save: (id: string, base_revision: number, content: object) =>
    apiFetch<{ revision: number }>(`/api/v1/contributions/${id}/draft`, { method: "PUT", headers: json, body: JSON.stringify({ base_revision, content }) }),
  discard: (id: string) => apiFetch<void>(`/api/v1/contributions/${id}/draft`, { method: "DELETE" }),
  consent: (id: string, c: Consent) =>
    apiFetch<unknown>(`/api/v1/contributions/${id}/consent`, { method: "POST", headers: json, body: JSON.stringify({ ...c, redistribution_allowed: false, derivative_use_allowed: false, ai_processing_allowed: false, consent_text_version: "provisional-0" }) }),
  preview: (id: string) => apiFetch<Preview>(`/api/v1/contributions/${id}/disclosure-preview`),
  submit: (id: string) => apiFetch<{ status: string; digest: string }>(`/api/v1/contributions/${id}/submit`, { method: "POST" }),
};

export interface Asset { id: string; media_type: string; width: number; height: number; byte_size: number; alt_text: string }
export const assetsApi = {
  list: (id: string) => apiFetch<Asset[]>(`/api/v1/contributions/${id}/assets`),
  upload: (id: string, file: File, alt_text: string) => {
    const f = new FormData(); f.append("file", file); f.append("alt_text", alt_text);
    return apiFetch<{ asset_id: string; note: string }>(`/api/v1/contributions/${id}/assets`, { method: "POST", body: f });
  },
  remove: (assetId: string) => apiFetch<void>(`/api/v1/contribution-assets/${assetId}`, { method: "DELETE" }),
  url: (assetId: string) => `/api/v1/contribution-assets/${assetId}/content`,  // authorised, same-origin, never a public URL
};
