/**
 * /handoff (M03-S2, T31): a guest's saved area waits here while they sign in, then the signed-in
 * person explicitly restores or discards it. Nothing is created automatically. The page URL never
 * carries the area; the draft is read from the server through this browser's HttpOnly cookie.
 */
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../../shared/api/client";
import { handoffApi, type HandoffDraft } from "../../shared/api/handoff";
import { useSession } from "../../shared/api/useSession";
import { setPlaceSelection } from "../../shared/map/placeSelection";
import { AuthSection } from "../../shared/components/Layout";

function bboxOf(g: HandoffDraft["geometry"]) {
  const pts = (g.type === "Polygon" ? [g.coordinates] : g.coordinates).flat(2);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return { w: Math.min(...xs), s: Math.min(...ys), e: Math.max(...xs), n: Math.max(...ys) };
}

const card: React.CSSProperties = {
  maxWidth: 440, width: "100%", background: "#FFFDF8", border: "1px solid #D4E4D0", borderRadius: 14,
  padding: 28, boxShadow: "0 6px 24px rgba(26,58,44,0.10)", color: "#1A3A2C",
};
const primary: React.CSSProperties = {
  padding: "10px 16px", borderRadius: 8, background: "#1A3A2C", color: "#F5F0E8", border: "none",
  fontWeight: 600, fontSize: 13, cursor: "pointer", fontFamily: "inherit",
};
const secondary: React.CSSProperties = { ...primary, background: "none", color: "#1A3A2C", border: "1px solid #C8D8C8" };

export function HandoffPage() {
  const session = useSession();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [notice, setNotice] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).get("auth_error")
      ? "Sign-in did not finish. Your area is still saved here; sign in again or discard it."
      : null);
  const [busy, setBusy] = useState(false);
  const draft = useQuery({
    queryKey: ["handoff", session?.authenticated ?? null],
    queryFn: handoffApi.get,
    enabled: session !== null,
    retry: false,
  });

  async function act(fn: () => Promise<void>) {
    setBusy(true);
    try { await fn(); } finally { setBusy(false); }
  }

  const restore = (d: HandoffDraft) => act(async () => {
    try {
      const restored = await handoffApi.claim(d.revision);
      setPlaceSelection({ bbox: bboxOf(restored.geometry), label: restored.label, region: restored.region });
      navigate("/explore/compare");
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setNotice("This area was changed in another tab. Here is the latest version.");
        await qc.invalidateQueries({ queryKey: ["handoff"] });
      } else {
        setNotice(e instanceof Error ? e.message : "Could not restore the area.");
        await qc.invalidateQueries({ queryKey: ["handoff"] });
      }
    }
  });

  const discard = () => act(async () => {
    await handoffApi.discard();
    setNotice("The saved area was discarded.");
    await qc.invalidateQueries({ queryKey: ["handoff"] });
  });

  const d = draft.data;
  const until = d ? new Date(d.expires_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "";

  return (
    <main style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#F5F0E8", padding: 24 }}>
      <section style={card} aria-labelledby="handoff-title">
        {notice && <p role="status" style={{ fontSize: 13, color: "#92400E", margin: "0 0 14px" }}>{notice}</p>}
        {(session === null || draft.isLoading) && <p aria-busy="true">Checking for a saved area…</p>}

        {draft.isError && (
          <>
            <h1 id="handoff-title" style={{ fontSize: 20, margin: "0 0 8px" }}>No area is waiting</h1>
            <p style={{ fontSize: 13, color: "#4A6B55" }}>Saved areas are kept on this device for 15 minutes and can be restored once.</p>
            <Link to="/map" style={{ color: "#1A3A2C", fontWeight: 600, fontSize: 13 }}>Explore the map</Link>
          </>
        )}

        {d && !session?.authenticated && (
          <>
            <h1 id="handoff-title" style={{ fontSize: 20, margin: "0 0 8px" }}>Sign in to analyse {d.label}</h1>
            <p style={{ fontSize: 13, color: "#4A6B55", margin: "0 0 16px" }}>
              {d.region && <>{d.region}. </>}This area is saved on this device until {until}. After you sign in you can restore it or discard it.
            </p>
            {/* the sign-in controls are styled for the dark sidebar; give them the same ground */}
            <div style={{ background: "#1A3A2C", borderRadius: 10, padding: "6px 4px" }}>
              <AuthSection handoff />
            </div>
            <button type="button" style={{ ...secondary, marginTop: 14 }} disabled={busy} onClick={discard}>Discard saved area</button>
          </>
        )}

        {d && session?.authenticated && (
          <>
            <h1 id="handoff-title" style={{ fontSize: 20, margin: "0 0 8px" }}>Restore {d.label}?</h1>
            <p style={{ fontSize: 13, color: "#4A6B55", margin: "0 0 16px" }}>
              {d.region && <>{d.region}. </>}You saved this area before signing in. Restoring opens it in the studio; nothing is created until you choose to.
            </p>
            <div style={{ display: "flex", gap: 10 }}>
              <button type="button" style={primary} disabled={busy} onClick={() => restore(d)}>Restore area</button>
              <button type="button" style={secondary} disabled={busy} onClick={discard}>Discard</button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}
