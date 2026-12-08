// Guest -> signed-in handoff (M03-S2, T31). The draft lives on the server behind an HttpOnly
// cookie for at most 15 minutes; nothing about it ever goes in a URL. Restoring is an explicit,
// one-time choice for the account whose sign-in the handoff started.
import { apiFetch } from "./client";

export interface HandoffDraft {
  geometry: GeoJSON.Polygon | GeoJSON.MultiPolygon;
  label: string;
  region: string;
  revision: number;
  status: "PENDING" | "BOUND";
  expires_at: string;
}

const json = { "Content-Type": "application/json" };

export const handoffApi = {
  save: (geometry: GeoJSON.Polygon, label: string, region: string, revision?: number) =>
    apiFetch<{ revision: number }>("/api/v1/handoff", {
      method: "POST", headers: json, body: JSON.stringify({ geometry, label, region, revision }),
    }),
  get: () => apiFetch<HandoffDraft>("/api/v1/handoff"),
  discard: () => fetch("/api/v1/handoff", { method: "DELETE", credentials: "same-origin" }),
  claim: (revision: number) =>
    apiFetch<HandoffDraft>("/api/v1/handoff/claim", { method: "POST", headers: json, body: JSON.stringify({ revision }) }),
};
