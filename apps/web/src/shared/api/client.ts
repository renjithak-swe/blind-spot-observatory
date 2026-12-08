import { csrfToken, fetchSession, sessionEnded } from "./auth";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

// Same-origin requests carry the HttpOnly session cookie by themselves; state changes also carry
// the CSRF token (M01-S4).
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (!SAFE.has((init?.method ?? "GET").toUpperCase())) {
    if (!csrfToken()) await fetchSession().catch(() => undefined);
    const token = csrfToken();
    if (token) headers.set("X-CSRF-Token", token);
  }
  const res = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!res.ok) {
    if (res.status === 401) sessionEnded();
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* ignore parse failure */ }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}
