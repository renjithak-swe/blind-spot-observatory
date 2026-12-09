import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { EditorialImage } from "../../../shared/components/EditorialImage";
import { setPlaceSelection } from "../../../shared/map/placeSelection";
import { ImageUnavailable } from "../../../shared/components/ImageUnavailable";
import { OSM_ATTRIBUTION, searchPlaces, type PlaceResult } from "../../../shared/api/places";

type NominatimResult = PlaceResult;

export function WelcomePage() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [results, setResults] = useState<NominatimResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [focused, setFocused] = useState(-1);
  const [error, setError] = useState<string | null>(null);

  async function doSearch() {
    if (!q.trim()) return;
    setLoading(true); setError(null);
    try {
      const data = (await searchPlaces(q.trim())).results;
      setResults(data); setOpen(true); setFocused(-1);
      if (data.length === 0) setError("No places found — try another name.");
    } catch (e) { setError(e instanceof Error ? e.message : "Search unavailable."); }
    finally { setLoading(false); }
  }

  function pick(r: NominatimResult) {
    const [s, n, w, e] = r.boundingbox.map(Number);
    const span = Math.max(e - w, n - s);
    let bbox: { w: number; s: number; e: number; n: number };
    if (span > 2) {
      const lat = Number(r.lat), lon = Number(r.lon);
      bbox = { w: lon - 0.1, s: lat - 0.1, e: lon + 0.1, n: lat + 0.1 };
    } else {
      bbox = { w, s, e, n };
    }
    setPlaceSelection({ bbox, label: r.display_name.split(",")[0], region: "", origin: "place" });
    navigate("/map");
  }

  function handleKeyDown(ev: React.KeyboardEvent) {
    if (!open) { if (ev.key === "Enter") { ev.preventDefault(); doSearch(); } return; }
    if (ev.key === "ArrowDown") { ev.preventDefault(); setFocused(f => Math.min(f + 1, results.length - 1)); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); setFocused(f => Math.max(f - 1, -1)); }
    else if (ev.key === "Enter") { ev.preventDefault(); if (focused >= 0) pick(results[focused]); else doSearch(); }
    else if (ev.key === "Escape") { setOpen(false); setFocused(-1); }
  }

  const PAD = "clamp(18px, 3.5vw, 40px)";

  return (
    <div style={{
      height: "100vh", display: "flex", flexDirection: "column",
      background: "#1A3A2C", color: "#F5F0E8",
      padding: `0 ${PAD}`, fontFamily: "inherit", overflow: "hidden", position: "relative", isolation: "isolate",
    }}>
      {/* Editorial Landsat image behind the content: illustrative, not an observation of any selected place (see /credits). */}
      <div aria-hidden="true" style={{ position: "absolute", inset: 0, zIndex: -1 }}>
        <EditorialImage id="landing-hero" sizes="100vw" priority tag={false} style={{ position: "absolute", inset: 0 }} />
        <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(26,58,44,0.88) 0%, rgba(26,58,44,0.72) 45%, rgba(26,58,44,0.92) 100%)" }} />
      </div>
      {/* ── Header — above hero in normal flow ── */}
      <header style={{
        display: "flex", justifyContent: "space-between", alignItems: "center",
        padding: "16px 0", flexShrink: 0,
      }}>
        <span style={{ fontWeight: 700, fontSize: 12, letterSpacing: "0.14em", textTransform: "uppercase", color: "#F5F0E8" }}>
          Blind Spot Observatory
        </span>
        <span style={{ fontSize: 10, letterSpacing: "0.1em", textTransform: "uppercase", color: "rgba(245,240,232,0.6)" }}>
          A Shared Planetary Observatory
        </span>
      </header>

      {/* ── Hero — framed rounded rectangle, no gradient ── */}
      <div style={{ flex: "1 1 0", minHeight: 0, borderRadius: 16, overflow: "hidden", position: "relative", marginBottom: 14 }}>
        <ImageUnavailable label="Imagery preview unavailable" style={{ width: "100%", height: "100%", fontSize: 13, background: "var(--color-forest-mid)", color: "rgba(245, 240, 232, 0.85)" }} />
      </div>

      {/* ── Headline + subtitle — full width ── */}
      <div style={{ flexShrink: 0, marginBottom: 12 }}>
        <h1 style={{
          fontFamily: "'Playfair Display', Georgia, serif",
          fontSize: "clamp(17px, 2.2vw, 26px)", fontWeight: 700,
          lineHeight: 1.25, color: "#F5F0E8", margin: "0 0 6px",
        }}>
          The Earth is observed in many ways. But never completely.
        </h1>
        <p style={{ fontSize: 12, lineHeight: 1.55, color: "rgba(245,240,232,0.6)", margin: 0 }}>
          Explore different ways of observing our planet. Discover what they reveal, question what they miss, and contribute perspectives that help us see differently.
        </p>
      </div>

      {/* ── Search card — full width, cream surface, no nested white box ── */}
      <div style={{ flexShrink: 0, marginBottom: 6, position: "relative" }}>
        <div style={{ background: "#F4F1EA", borderRadius: 16, padding: "16px 20px" }}>
          <label style={{ display: "block", fontSize: 13, fontWeight: 700, color: "#1A3A2C", marginBottom: 10 }}>
            What place would you like to explore?
          </label>
          <div style={{
            display: "flex", alignItems: "center", gap: 8,
            borderTop: "1px solid rgba(26,58,44,0.12)", paddingTop: 10,
          }}>
            <svg width={14} height={14} viewBox="0 0 14 14" fill="none" stroke="#7A9E82" strokeWidth={1.6} style={{ flexShrink: 0 }}>
              <circle cx={6} cy={6} r={4.5} /><line x1={9.5} y1={9.5} x2={13} y2={13} />
            </svg>
            <input
              type="text" value={q}
              onChange={e => { setQ(e.target.value); setOpen(false); }}
              onKeyDown={handleKeyDown}
              placeholder="Search a city, lake, forest or river…"
              style={{
                flex: 1, fontSize: 13, background: "none", border: "none", outline: "none",
                color: "#1A3A2C", fontFamily: "inherit", padding: 0,
              }}
              aria-label="Place search" aria-autocomplete="list" aria-expanded={open}
            />
            {loading && <div style={{ width: 13, height: 13, border: "2px solid #C8D8C0", borderTopColor: "#7A9E82", borderRadius: "50%", animation: "spin 0.7s linear infinite", flexShrink: 0 }} />}
            {q && !loading && (
              <button onClick={() => { setQ(""); setOpen(false); setResults([]); }} style={{ background: "none", border: "none", cursor: "pointer", color: "#7A9E82", lineHeight: 1, padding: "0 2px", flexShrink: 0, fontSize: 16 }}>×</button>
            )}
          </div>
          {error && <p style={{ margin: "6px 0 0", fontSize: 11, color: "#9B4E2F" }}>{error}</p>}
        </div>

        {/* Autocomplete dropdown */}
        {open && results.length > 0 && (
          <ul role="listbox" style={{
            position: "absolute", top: "calc(100% + 4px)", left: 0, right: 0, zIndex: 20,
            background: "#FDFAF5", border: "1px solid #C8D8C8", borderRadius: 10,
            listStyle: "none", margin: 0, padding: "4px 0",
            boxShadow: "0 8px 24px rgba(0,0,0,0.15)", overflow: "hidden",
          }}>
            {results.map((r, i) => {
              const parts = r.display_name.split(",");
              return (
                <li key={`${r.osm_type}${r.osm_id}`} role="option" aria-selected={focused === i}>
                  <button onClick={() => pick(r)} onMouseEnter={() => setFocused(i)} style={{
                    width: "100%", textAlign: "left", padding: "9px 16px",
                    background: focused === i ? "#EDE7DA" : "transparent",
                    border: "none", borderBottom: "1px solid #EDE7DA",
                    cursor: "pointer", display: "flex", alignItems: "center", gap: 10, fontFamily: "inherit",
                  }}>
                    <svg width={11} height={13} viewBox="0 0 11 13" fill="#B8762A" style={{ flexShrink: 0 }}>
                      <path d="M5.5 0C3 0 1 2 1 4.5c0 3.4 4.5 8.5 4.5 8.5S10 7.9 10 4.5C10 2 8 0 5.5 0zm0 6a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z" />
                    </svg>
                    <span style={{ flex: 1, minWidth: 0 }}>
                      <span style={{ fontSize: 13, fontWeight: 600, color: "#1A3A2C", display: "block" }}>{parts[0]}</span>
                      {parts.length > 1 && <span style={{ fontSize: 11, color: "#7A9E82" }}>{parts.slice(1, 3).join(",").trim()}</span>}
                    </span>
                    <svg width={12} height={12} viewBox="0 0 12 12" fill="none" stroke="#C8D8C8" strokeWidth={1.5} style={{ flexShrink: 0 }}>
                      <line x1={2} y1={6} x2={10} y2={6} /><path d="M6 2l4 4-4 4" />
                    </svg>
                  </button>
                </li>
              );
            })}
            <li role="presentation" style={{ fontSize: 10, color: "rgba(245,240,232,0.7)", padding: "4px 12px", listStyle: "none" }}>{OSM_ATTRIBUTION}</li>
          </ul>
        )}
      </div>

      {/* ── Three entries (prototype 01): Observe → 02, Question → 04, Participate → 06 (M10, not built) ── */}
      <div style={{ flexShrink: 0, display: "grid", gap: 10, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", margin: "14px 0 4px" }}>
        {[
          { n: "01", t: "Observe", d: "Find different observations of a place.", to: "/map", cta: "Explore" },
          { n: "02", t: "Question", d: "Discover what those observations cannot tell us.", to: "/explore/blind-spots", cta: "Explore" },
          { n: "03", t: "Participate", d: "Contribute experiences, methods and new questions.", to: undefined, cta: "Ask a question", alt: "/explore/question-lab" },
        ].map((e) => (
          <div key={e.n} style={{ background: "rgba(245,240,232,0.07)", border: "1px solid rgba(245,240,232,0.14)", borderRadius: 12, padding: "10px 14px", color: "#F5F0E8" }}>
            <div style={{ fontSize: 10, letterSpacing: "0.14em", color: "rgba(245,240,232,0.5)" }}>{e.n}</div>
            <h2 style={{ margin: "2px 0", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 16 }}>{e.t}</h2>
            <p style={{ margin: "0 0 6px", fontSize: 11, color: "rgba(245,240,232,0.65)" }}>{e.d}</p>
            {e.to ? <Link to={e.to} style={{ color: "#E6B877", fontSize: 12 }}>{e.cta} →</Link>
              : <>
                  <span role="note" style={{ fontSize: 11, color: "rgba(245,240,232,0.5)" }}>Perspective pathways open with the Perspectives Gateway (M10). </span>
                  <Link to={e.alt!} style={{ color: "#E6B877", fontSize: 12 }}>{e.cta} →</Link>
                </>}
          </div>
        ))}
      </div>

      {/* ── Footer ── */}
      <div style={{
        display: "flex", justifyContent: "space-between", alignItems: "center",
        padding: "12px 0", flexShrink: 0,
      }}>
        <span style={{ display: "flex", gap: 16, flexWrap: "wrap", fontSize: 10, letterSpacing: "0.14em", textTransform: "uppercase" }}>
          <Link to="/how-it-works" style={{ color: "rgba(245,240,232,0.75)", textDecoration: "none" }}>How the observatory works</Link>
          <Link to="/credits" style={{ color: "rgba(245,240,232,0.6)", textDecoration: "none" }}>Illustrative background image · credits</Link>
          <span role="note" style={{ color: "rgba(245,240,232,0.4)" }} title="Needs the Unanswered Atlas (M14); no questions are shown until published ones exist">Unanswered questions: not yet available (M14)</span>
        </span>
        <Link to="/map" style={{ fontSize: 10, letterSpacing: "0.14em", textTransform: "uppercase", color: "rgba(245,240,232,0.6)", textDecoration: "none", display: "flex", alignItems: "center", gap: 4 }}>
          Explore the map
          <svg width={10} height={10} viewBox="0 0 10 10" fill="none" stroke="currentColor" strokeWidth={1.6}><line x1={2} y1={8} x2={8} y2={2} /><path d="M4 2h4v4" /></svg>
        </Link>
      </div>

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
    </div>
  );
}
