// Common frame of the approved screens 03a/04/05/11: green rail, "Back to …", serif title with an
// italic question, and the place chip at the top right. Content is passed in; nothing is fetched here.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { NarrowSidebar, C } from "../../features/explore/pages/PlaceObservatoryPage";
import { useNarrow } from "../hooks/useNarrow";

export const serif = "'Playfair Display', Georgia, serif";
export const card = { background: C.paper, border: `1px solid ${C.line}`, borderRadius: 14, padding: 16, minWidth: 0 } as const;
export const darkCard = { ...card, background: C.ink, color: C.paper, border: "none" } as const;

export function ScreenShell({ back, title, subtitle, kicker, place, children, railPath = "/investigations" }: {
  back: { to: string; label: string }; title: string; subtitle: string; kicker?: string;
  place?: { label: string; detail?: string }; children: ReactNode; railPath?: string;
}) {
  const narrow = useNarrow();
  return (
    <div style={{ display: "flex", minHeight: "100vh", background: C.sel }}>
      {!narrow && <NarrowSidebar activePath={railPath} />}
      <main style={{ flex: 1, padding: narrow ? 16 : "22px 28px", minWidth: 0 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
          <div>
            <Link to={back.to} style={{ fontSize: 12, color: C.muted, textDecoration: "none" }}>← {back.label}</Link>
            {railPath === "/investigations" && <Link to="/investigations" style={{ fontSize: 12, color: C.warn, textDecoration: "none", marginLeft: 16 }}>Saved investigations →</Link>}
            {kicker && <div style={{ fontSize: 11, letterSpacing: "0.12em", textTransform: "uppercase", color: C.body, marginTop: 8 }}>{kicker}</div>}
            <h1 style={{ margin: "4px 0 2px", fontFamily: serif, fontSize: narrow ? 28 : 40, color: C.ink, fontWeight: 600 }}>{title}</h1>
            <p style={{ margin: "0 0 14px", fontFamily: serif, fontStyle: "italic", fontSize: narrow ? 15 : 19, color: C.body }}>{subtitle}</p>
          </div>
          {place && (
            <div aria-label="Place" style={{ ...card, padding: "8px 16px", borderRadius: 999, fontSize: 13, color: C.ink, whiteSpace: "nowrap" }}>
              ⌖ {place.label}{place.detail ? ` · ${place.detail}` : ""}
            </div>
          )}
        </div>
        {children}
      </main>
    </div>
  );
}
