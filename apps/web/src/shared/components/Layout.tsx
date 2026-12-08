import { NavLink } from "react-router-dom";
import { useState } from "react";
import type { ReactNode, FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { devSignIn, signInWithProvider, signOut } from "../api/auth";
import { useSession } from "../api/useSession";

// Fixed reasons from the API's ?auth_error= redirect; the provider's own text is never shown.
const AUTH_ERRORS: Record<string, string> = {
  login_cancelled: "Sign-in was cancelled.",
  login_expired: "The sign-in link expired. Please try again.",
  account_disabled: "This account is disabled.",
};

/** `handoff`: this sign-in continues a guest's saved area; any other sign-in discards it (M03-S2). */
export function AuthSection({ handoff = false }: { handoff?: boolean }) {
  const session = useSession();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(() => {
    const code = new URLSearchParams(window.location.search).get("auth_error");
    return code ? AUTH_ERRORS[code] ?? "Sign-in failed. Please try again." : null;
  });
  const [username, setUsername] = useState("");

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await qc.invalidateQueries();  // what is visible depends on who is signed in
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  if (!session) return <div className="auth-section" aria-busy="true" />;

  if (session.authenticated) {
    return (
      <div className="auth-section">
        <span className="auth-user">{session.actor?.display_name}</span>
        <button className="auth-signout" disabled={busy} onClick={() => run(signOut)}>
          Sign out
        </button>
      </div>
    );
  }

  return (
    <div className="auth-form">
      {session.methods.oidc && (
        <button type="button" onClick={() => signInWithProvider(undefined, handoff)}>
          Sign in
        </button>
      )}
      {session.methods.dev && (
        <form onSubmit={(e: FormEvent) => { e.preventDefault(); void run(() => devSignIn(username, handoff)).then(() => setUsername("")); }}>
          <input
            type="text"
            placeholder="Dev username"
            aria-label="Dev username (development sign-in, no password)"
            value={username}
            onChange={e => setUsername(e.target.value)}
            autoComplete="username"
            required
          />
          <button type="submit" disabled={busy}>
            {busy ? "Signing in…" : "Dev sign in"}
          </button>
        </form>
      )}
      {error && <p className="auth-error" role="alert">{error}</p>}
    </div>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Main navigation">
        <div className="sidebar-logo">
          <div style={{ fontFamily: "'Playfair Display', Georgia, serif", fontWeight: 700, fontSize: 18, letterSpacing: "-0.01em", color: "var(--sidebar-text)", lineHeight: 1 }}>BSO</div>
          <p style={{ margin: "3px 0 0", fontSize: 10, letterSpacing: "0.08em", textTransform: "uppercase", color: "var(--sidebar-muted)", lineHeight: 1.3 }}>Blind Spot Observatory</p>
        </div>
        <nav className="sidebar-nav">
          <NavLink to="/map" className={({ isActive }) => isActive ? "active" : ""}>
            <span>Explore</span>
          </NavLink>
          <NavLink to="/investigations" className={({ isActive }) => isActive ? "active" : ""}>
            <span>Investigations</span>
          </NavLink>
        </nav>
        <AuthSection />
      </aside>
      <main className="main-content">
        {children}
      </main>
    </div>
  );
}
