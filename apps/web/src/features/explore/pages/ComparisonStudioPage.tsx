/**
 * ComparisonStudioPage — Screen 03a (03a-comparison.jpg), D-VS-1 slice D.
 * Two catalogue observations chosen on Screen 03, shown side by side as provider metadata and
 * display-only quicklooks. Nothing here is computed: quantitative comparison (difference, area
 * statistics, verdict) needs registered evidence in a saved investigation, so it is disabled with
 * its reason. Nothing is registered or saved unless the person asks (SaveArea).
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { usePlaceSelection, type CompareCandidate } from "../../../shared/map/placeSelection";
import { itemThumbnailUrl } from "../../discovery/thumbnailPolicy";
import { CandidatePassport } from "../../evidence/components/SensorPassport";
import { useSession } from "../../../shared/api/useSession";
import { useNarrow } from "../../../shared/hooks/useNarrow";
import { SaveArea, NarrowSidebar, C, bboxArea, formatDate, platformName, sceneCloud, note } from "./PlaceObservatoryPage";

function Card({ side, cand }: { side: "A" | "B"; cand: CompareCandidate }) {
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  const thumb = itemThumbnailUrl(cand.item);
  const instrument = cand.item.instrument.value == null ? "unknown" : String(cand.item.instrument.value);
  return (
    <section aria-label={`Observation ${side}`} style={{ flex: 1, minWidth: 260, background: C.paper, border: `1px solid ${C.line}`, borderRadius: 12, overflow: "hidden" }}>
      <header style={{ padding: "12px 14px", borderBottom: `1px solid ${C.line}` }}>
        <div style={{ fontSize: 10, color: C.muted, letterSpacing: "0.08em" }}>OBSERVATION {side}</div>
        <h2 style={{ margin: "2px 0", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 20, color: C.ink }}>{platformName(cand.item)}</h2>
        <div style={{ fontSize: 11, color: C.body }}>{formatDate(cand.acquiredAt)} · instrument {instrument}</div>
        <div style={{ fontSize: 11, color: C.body }}>Scene cloud: {sceneCloud(cand.item)} (scene-wide, not this area)</div>
      </header>
      <div style={{ background: C.ink, minHeight: 180, display: "flex", alignItems: "center", justifyContent: "center" }}>
        {thumb && !failed
          ? <img src={thumb} alt={`Provider quicklook of observation ${side}: whole scene`} referrerPolicy="no-referrer" onError={() => setFailed(true)} style={{ width: "100%", maxHeight: 280, objectFit: "cover" }} />
          : <span role="img" aria-label="Quicklook unavailable" style={{ color: C.muted, fontSize: 12 }}>Quicklook unavailable</span>}
      </div>
      <p style={{ ...note, padding: "6px 14px 0", color: C.muted }}>Provider quicklook: whole scene, display only, not evidence.</p>
      <div style={{ padding: "0 14px 12px" }}>
        <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)}
          style={{ background: "none", border: "none", padding: 0, color: C.warn, fontSize: 12, cursor: "pointer", fontFamily: "inherit" }}>
          {open ? "Hide sensor passport" : "Show sensor passport"}
        </button>
        {open && <CandidatePassport provider={cand.provider} collection={cand.collection} itemId={cand.itemId} />}
      </div>
    </section>
  );
}

export function ComparisonStudioPage() {
  const selection = usePlaceSelection();
  const narrow = useNarrow();
  const session = useSession();
  const cmp = selection?.compare;

  if (!selection || !cmp) {
    return (
      <div style={{ padding: 32, background: C.paper, minHeight: "100vh" }}>
        <h1 style={{ fontFamily: "'Playfair Display', Georgia, serif", color: C.ink }}>Comparison Studio</h1>
        <p role="status" style={note}>No two observations are chosen. The choice is held in memory only and is lost on reload.</p>
        <Link to="/explore/place" style={{ color: C.warn, fontSize: 13 }}>Choose two observations on the place page →</Link>
        {" · "}<Link to="/map" style={{ color: C.warn, fontSize: 13 }}>Back to map</Link>
      </div>
    );
  }

  const [a, b] = cmp;
  const sameDay = a.acquiredAt.slice(0, 10) === b.acquiredAt.slice(0, 10);
  const days = Math.round(Math.abs(Date.parse(a.acquiredAt) - Date.parse(b.acquiredAt)) / 86_400_000);
  const signedIn = session?.authenticated === true;
  const quantReason = signedIn
    ? "Difference, area statistics and verdict need these scenes registered as evidence in a saved investigation. Save the area below, then register them in its Map tab."
    : "Difference, area statistics and verdict need registered evidence in a saved investigation. Sign in and save the area to run them.";

  return (
    <div style={{ display: "flex", minHeight: "100vh", background: C.sel }}>
      {!narrow && <NarrowSidebar activePath="/map" />}
      <main style={{ flex: 1, padding: narrow ? 16 : 24, minWidth: 0 }}>
        <Link to="/explore/place" style={{ fontSize: 11, color: C.muted, textDecoration: "none" }}>← Back to the place</Link>
        <h1 style={{ margin: "6px 0 2px", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 30, color: C.ink }}>Comparison Studio</h1>
        <p style={{ margin: "0 0 4px", fontStyle: "italic", color: C.body }}>Do these observations tell the same story?</p>
        <p style={{ ...note, marginBottom: 14 }}>{selection.label} · {bboxArea(selection.bbox)} · {selection.origin === "user" ? "user-defined area" : "bounding box of the searched place, not its boundary"}</p>

        <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginBottom: 14 }}>
          <Card side="A" cand={a} />
          <Card side="B" cand={b} />
        </div>

        <div style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
          <section aria-label="Observation timeline" style={{ flex: 2, minWidth: 260, background: C.paper, border: `1px solid ${C.line}`, borderRadius: 12, padding: 14 }}>
            <h2 style={{ margin: "0 0 6px", fontSize: 13, color: C.ink }}>Observation timeline</h2>
            <p style={note}>A: {formatDate(a.acquiredAt)} · B: {formatDate(b.acquiredAt)}</p>
            <p style={note}>{sameDay ? "Both were acquired on the same day, possibly by different sensors." : `${days} day${days === 1 ? "" : "s"} apart. Change in between is not observed by either; a gap is not "unchanged".`}</p>
          </section>

          <section aria-label="Quantitative comparison" style={{ flex: 3, minWidth: 260, background: C.paper, border: `1px solid ${C.line}`, borderRadius: 12, padding: 14 }}>
            <h2 style={{ margin: "0 0 6px", fontSize: 13, color: C.ink }}>Overlay, area comparison and difference map</h2>
            <button type="button" disabled aria-describedby="quant-reason" style={{ padding: "7px 12px", borderRadius: 8, border: `1px solid ${C.line}`, background: C.sel, color: C.muted, cursor: "not-allowed", fontFamily: "inherit" }}>
              Compare quantitatively
            </button>
            <p id="quant-reason" style={{ ...note, marginTop: 8 }}>Not available yet: {quantReason}</p>
            <SaveArea bbox={selection.bbox} label={selection.label} region={selection.region} isLoggedIn={signedIn} />
          </section>
        </div>
      </main>
    </div>
  );
}
