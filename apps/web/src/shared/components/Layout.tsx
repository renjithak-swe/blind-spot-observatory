import { NavLink } from "react-router-dom";
import { useState, useEffect, useCallback } from "react";
import type { ReactNode, FormEvent } from "react";
import { getStoredUser, clearToken, login } from "../api/auth";

function AuthSection() {
  const [user, setUser] = useState<string | null>(getStoredUser);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const refresh = useCallback(() => setUser(getStoredUser()), []);

  useEffect(() => {
    window.addEventListener("bso-auth", refresh);
    return () => window.removeEventListener("bso-auth", refresh);
  }, [refresh]);

  async function handleLogin(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username, password);
      setUsername("");
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  if (user) {
    return (
      <div className="auth-section">
        <span className="auth-user">{user}</span>
        <button
          className="auth-signout"
          onClick={() => { clearToken(); }}
        >
          Sign out
        </button>
      </div>
    );
  }

  return (
    <form className="auth-form" onSubmit={handleLogin}>
      <input
        type="text"
        placeholder="Username"
        value={username}
        onChange={e => setUsername(e.target.value)}
        autoComplete="username"
        required
      />
      <input
        type="password"
        placeholder="Password"
        value={password}
        onChange={e => setPassword(e.target.value)}
        autoComplete="current-password"
        required
      />
      {error && <p className="auth-error">{error}</p>}
      <button type="submit" disabled={busy}>
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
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
