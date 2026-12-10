import { csrfToken, fetchSession, sessionEnded } from "./auth";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

// Same-origin requests carry the HttpOnly session cookie by themselves; state changes also carry
// the CSRF token (M01-S4).
async function send(path: string, init: RequestInit | undefined, refresh: boolean): Promise<Response> {
  const headers = new Headers(init?.headers);
  if (!SAFE.has((init?.method ?? "GET").toUpperCase())) {
    if (refresh || !csrfToken()) await fetchSession().catch(() => undefined);
    const token = csrfToken();
    if (token) headers.set("X-CSRF-Token", token);
  }
  return fetch(path, { ...init, headers, credentials: "same-origin" });
}

/** A binary response (an image) from a POST, with the same session and CSRF handling. */
export async function apiBlob(path: string, init?: RequestInit): Promise<{ blob: Blob; headers: Headers }> {
  const res = await send(path, init, false);
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${res.statusText}`);
  return { blob: await res.blob(), headers: res.headers };
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  let res = await send(path, init, false);
  // A sign-in in another tab rotates the session, so this tab's CSRF token is stale: refresh once.
  if (res.status === 403 && !SAFE.has((init?.method ?? "GET").toUpperCase())) {
    const body = await res.clone().json().catch(() => ({})) as { detail?: unknown };
    if (body.detail === "CSRF check failed") res = await send(path, init, true);
  }
  if (!res.ok) {
    if (res.status === 401) sessionEnded();
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* ignore parse failure */ }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}
