/** Mockup 16, the Unanswered Atlas. Nothing can be published to it yet (M13), so it draws no pins,
 * no counts and no example inquiries: every part says what it would hold and that it is empty. */
import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { ScreenShell, card, darkCard, serif } from "../../shared/components/ScreenShell";
import { ESRI_IMAGERY_ATTRIBUTION } from "../../shared/map/basemap";
import { C } from "../../shared/theme";

const FOCUS = [
  ["Observation gaps", "Where observations are missing or limited."],
  ["Unanswered questions", "Questions that existing evidence cannot yet resolve."],
  ["Contested interpretations", "Places where different analyses or accounts coexist."],
  ["Overlooked living systems", "Species, habitats or relationships that receive limited attention."],
  ["Community inquiries", "Questions and concerns raised by local people."],
  ["Alternative observations", "New methods, instruments or perspectives to explore."],
] as const;

const LEGEND = [
  ["Documented blind spot", "A limitation or gap has been identified and described.", "#2F5D3A"],
  ["Open investigation", "Being explored with contributions and discussion.", "#B7860B"],
  ["Limited coverage", "Some data exists, but not enough in space, time or scale.", "#5B8AA0"],
  ["Limited participation", "Relevant, but with few contributions or perspectives so far.", "#B98A86"],
  ["Unassessed", "Not yet studied for potential blind spots. This is every place not listed.", "transparent"],
] as const;

const TOPICS = ["Ecosystems", "Water systems", "Urban landscapes", "Biodiversity", "Coasts & oceans", "Climate & change"];

function WorldMap() {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!el.current) return;
    const map = new maplibregl.Map({
      container: el.current, center: [20, 15], zoom: 0.6, attributionControl: { compact: false },
      style: { version: 8, sources: { esri: { type: "raster", tileSize: 256, attribution: ESRI_IMAGERY_ATTRIBUTION, tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"] } },
        layers: [{ id: "base", type: "raster", source: "esri" }] },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-left");
    return () => map.remove();
  }, []);
  return <div ref={el} role="region" aria-label="World map with no published inquiries" style={{ height: 380, borderRadius: 12, overflow: "hidden" }} />;
}

export function AtlasPage() {
  const small: React.CSSProperties = { fontSize: 12, color: C.body, lineHeight: 1.5 };
  return (
    <ScreenShell back={{ to: "/map", label: "Back to Observatory" }} kicker="The Unanswered Atlas" railPath="/atlas"
      title="The planet is full of questions we haven't learned to ask."
      subtitle="A global atlas that maps uncertainty, contested interpretations, overlooked areas, and opportunities for inquiry.">
      <p role="status" style={{ ...card, ...small, marginBottom: 14 }}><strong style={{ color: C.ink }}>Nothing is published to the atlas yet.</strong>{" "}
        Publishing an inquiry needs review and agreement on how precisely a place may be shown, which this prototype does not have. Saved investigations stay private.</p>

      <ul aria-label="Explore by focus" style={{ listStyle: "none", margin: "0 0 14px", padding: 0, display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 10 }}>
        {FOCUS.map(([title, text]) => (
          <li key={title} style={{ ...card, textAlign: "center" }}>
            <strong style={{ fontFamily: serif, fontSize: 15, color: C.ink }}>{title}</strong>
            <div style={small}>{text}</div>
            <div style={{ fontSize: 11, color: C.muted }}>None published</div>
          </li>
        ))}
      </ul>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, alignItems: "flex-start" }}>
        <section aria-label="Atlas map" style={{ ...card, flex: "3 1 420px" }}>
          <WorldMap />
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
            <span style={{ ...small, border: `1px solid ${C.line}`, borderRadius: 999, padding: "4px 12px", fontWeight: 600 }}>All inquiries (0)</span>
            {TOPICS.map((t) => <span key={t} style={{ ...small, border: `1px solid ${C.line}`, borderRadius: 999, padding: "4px 12px", color: C.muted }}>{t}</span>)}
          </div>
        </section>
        <section aria-label="Legend" style={{ ...card, flex: "1 1 230px" }}>
          <h2 style={{ margin: "0 0 10px", fontSize: 11, letterSpacing: "0.1em", textTransform: "uppercase", color: C.ink }}>Legend · investigation status</h2>
          <dl style={{ margin: 0, display: "grid", gap: 10 }}>
            {LEGEND.map(([term, text, colour]) => (
              <div key={term} style={{ display: "flex", gap: 10 }}>
                <span aria-hidden style={{ width: 14, height: 14, marginTop: 2, flexShrink: 0, borderRadius: "50%", background: colour, border: colour === "transparent" ? `1px dashed ${C.muted}` : "none" }} />
                <div><dt style={{ ...small, fontWeight: 700, color: C.ink }}>{term}</dt><dd style={{ ...small, margin: 0 }}>{text}</dd></div>
              </div>
            ))}
          </dl>
          <p style={{ ...small, marginBottom: 0, borderTop: `1px solid ${C.line}`, paddingTop: 10 }}>An empty map must never imply an absence of environmental concerns.</p>
        </section>
      </div>

      <h2 style={{ fontFamily: serif, fontSize: 22, color: C.ink, margin: "18px 0 8px" }}>Featured investigations</h2>
      <div style={{ ...darkCard, display: "flex", flexWrap: "wrap", gap: 14, alignItems: "center", justifyContent: "space-between" }}>
        <span style={{ fontSize: 13 }}>None are published. You can start from a place you care about.</span>
        <span style={{ display: "flex", gap: 16, fontSize: 13 }}>
          <Link to="/map" style={{ color: C.paper }}>Search a place →</Link>
          <Link to="/how-it-works" style={{ color: C.paper }}>How the observatory works →</Link>
        </span>
      </div>
    </ScreenShell>
  );
}
