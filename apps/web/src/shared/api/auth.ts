const TOKEN_KEY = "bso_token";
const USER_KEY = "bso_user";

export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}

export function getStoredUser(): string | null {
  try { return localStorage.getItem(USER_KEY); } catch { return null; }
}

export function setToken(token: string, username: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.setItem(USER_KEY, username);
  } catch { /* private window or storage blocked */ }
}

export function clearToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  } catch { /* ignore */ }
  window.dispatchEvent(new Event("bso-auth"));
}

// Dev identity only (M01-S1): username, no password. The OIDC session (M01-S4) replaces this,
// and the token leaves localStorage then (recorded gap).
export async function login(username: string): Promise<void> {
  const res = await fetch("/api/v1/auth/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({})) as { detail?: string };
    throw new Error(body?.detail ?? `Login failed (${res.status})`);
  }
  const data = await res.json() as { access_token: string };
  setToken(data.access_token, username);
  window.dispatchEvent(new Event("bso-auth"));
}
