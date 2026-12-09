import { setPlaceSelection } from "../map/placeSelection";
// Browser session (M01-S4 BFF). The session lives in an HttpOnly cookie the page cannot read;
// no token is ever stored in localStorage or sessionStorage. The page keeps only the CSRF token
// (in memory) that the API hands out with GET /api/v1/auth/session.

export interface SessionInfo {
  authenticated: boolean;
  methods: { oidc: boolean; dev: boolean };
  csrf_token?: string;
  actor?: { id: string; display_name: string };
}

let csrf: string | null = null;

// Builds before M01-S4 kept a Bearer token here; remove it once (nothing reads it any more).
try { localStorage.removeItem("bso_token"); localStorage.removeItem("bso_user"); } catch { /* storage blocked */ }

export function csrfToken(): string | null {
  return csrf;
}

function changed(): void {
  window.dispatchEvent(new Event("bso-auth"));
}

export async function fetchSession(): Promise<SessionInfo> {
  const res = await fetch("/api/v1/auth/session", { credentials: "same-origin" });
  if (!res.ok) throw new Error(`Session check failed (${res.status})`);
  const info = await res.json() as SessionInfo;
  csrf = info.authenticated ? info.csrf_token ?? null : null;
  return info;
}

/** The API answered 401: the session ended (expiry, logout elsewhere, account disabled). */
export function sessionEnded(): void {
  csrf = null;
  changed();
}

/** Full-page navigation to the provider; the API validates `returnTo` (local paths only). */
export function signInWithProvider(returnTo: string = window.location.pathname + window.location.search,
                                   handoffArea = false): void {
  // handoffArea: this sign-in continues a guest's saved area (M03-S2); the API then returns to /handoff.
  const q = new URLSearchParams({ return_to: returnTo });
  if (handoffArea) q.set("handoff_area", "true");
  window.location.assign(`/api/v1/auth/login?${q}`);
}

// Dev identity only (development/test): username, no password, same cookie session as OIDC.
export async function devSignIn(username: string, handoffArea = false): Promise<void> {
  const res = await fetch("/api/v1/auth/dev-session", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams(handoffArea ? { username, handoff_area: "true" } : { username }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({})) as { detail?: string };
    throw new Error(typeof body?.detail === "string" ? body.detail : `Sign-in failed (${res.status})`);
  }
  changed();
}

export async function signOut(): Promise<void> {
  setPlaceSelection(null);  // shared device: the next person does not inherit this exploration (T31)
  if (!csrf) await fetchSession().catch(() => undefined);
  const res = await fetch("/api/v1/auth/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: csrf ? { "X-CSRF-Token": csrf } : {},
  });
  csrf = null;
  const body = res.ok ? await res.json().catch(() => ({})) as { logout_url?: string | null } : {};
  // The provider's own session ends too, if it offers RP-initiated logout (URL built by the API).
  // Only an https (or same-origin) URL is followed: never a javascript: or data: URL from a response.
  const dest = body.logout_url ? new URL(body.logout_url, window.location.origin) : null;
  if (dest && (dest.protocol === "https:" || dest.origin === window.location.origin)) window.location.assign(dest.href);
  else changed();
}
