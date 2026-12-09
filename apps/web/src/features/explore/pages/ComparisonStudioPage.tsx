/**
 * ComparisonStudioPage — Screen 03a (03a-comparison.jpg), D-VS-1 slice D.
 * Two catalogue observations chosen on Screen 03, shown side by side as provider metadata and
 * display-only quicklooks. Nothing here is computed: quantitative comparison (difference, area
 * statistics, verdict) needs registered evidence in a saved investigation, so it is disabled with
 * its reason. Nothing is registered or saved unless the person asks (SaveArea).
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { evidenceApi } from "../../evidence/api";
import { ProcessingPanel } from "../../processing/components/ProcessingPanel";
import { ComparisonMapView } from "../../processing/components/ComparisonMapView";
import { ScreenShell, card as shellCard, darkCard, serif } from "../../../shared/components/ScreenShell";
import { useScreenContext } from "../../../shared/hooks/useScreenContext";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";
import { screenPath } from "../../../shared/navigation";
import { usePlaceSelection, type CompareCandidate } from "../../../shared/map/placeSelection";
import { itemThumbnailUrl } from "../../discovery/thumbnailPolicy";
import { CandidatePassport } from "../../evidence/components/SensorPassport";
import { useSession } from "../../../shared/api/useSession";
import { SaveArea, C, bboxArea, formatDate, platformName, sceneCloud, note } from "./PlaceObservatoryPage";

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

// Registers the two compared observations as evidence of a saved investigation: an explicit action, never automatic.
function RegisterPair({ investigationId, pair }: { investigationId: string; pair: [CompareCandidate, CompareCandidate] }) {
  const qc = useQueryClient();
  const reg = useMutation({
    mutationFn: async () => {
      for (const c of pair) await evidenceApi.register(investigationId, { provider: c.provider, collection: c.collection, provider_item_id: c.itemId });
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["investigation-evidence", investigationId] }); },
  });
  return (
    <section aria-labelledby="cs-reg" style={shellCard}>
      <h2 id="cs-reg" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>Bring these two observations into the analysis</h2>
      <p style={note}>Registering records each scene as evidence of this investigation (a new immutable evidence version with its sensor passport). Nothing is registered until you press the button.</p>
      <button type="button" style={{ ...darkCard, padding: "9px 16px", borderRadius: 10, cursor: "pointer", fontFamily: "inherit" }} disabled={reg.isPending || reg.isSuccess} onClick={() => reg.mutate()}>
        {reg.isPending ? "Registering…" : reg.isSuccess ? "Registered" : "Register both observations as evidence"}
      </button>
      {reg.isSuccess && <p role="status" style={note}>Registered. Run NDVI on each below, then compare the two results.</p>}
      {reg.error && <ErrorMessage error={reg.error} />}
    </section>
  );
}

// Screen 03a. Guest: read-only A/B metadata + quicklooks (nothing computed). Saved investigation
// (/investigations/:id/compare): the analytical experience in the same screen: viewers, opacity,
// legends, verdict, difference, coverage, pixel inspection, method, provenance, replay, job states.
export function ComparisonStudioPage() {
  const ctx = useScreenContext();
  const selection = usePlaceSelection();
  const session = useSession();
  const invId = ctx.investigationId;
  const cmp = selection?.compare;
  const signedIn = session?.authenticated === true;
  const back = invId ? { to: `/investigations/${invId}`, label: "Back to the investigation" } : { to: "/explore/place", label: "Back to the place" };

  if (!cmp && !invId) {
    return (
      <ScreenShell back={{ to: "/map", label: "Back to the map" }} title="Comparison Studio" subtitle="Do these observations tell the same story?">
        <p role="status" style={note}>No two observations are chosen. The choice is held in memory only and is lost on reload.</p>
        <Link to="/explore/place" style={{ color: C.warn, fontSize: 13 }}>Choose two observations on the place page →</Link>
      </ScreenShell>
    );
  }

  const place = ctx.label ? { label: ctx.label, detail: selection && !invId ? bboxArea(selection.bbox) : undefined } : undefined;
  const quantReason = signedIn
    ? "Difference, area statistics and verdict need these scenes registered as evidence in a saved investigation. Save the area below, then open this studio from it."
    : "Difference, area statistics and verdict need registered evidence in a saved investigation. Sign in and save the area to run them.";
  const a = cmp?.[0], b = cmp?.[1];
  const sameDay = a && b && a.acquiredAt.slice(0, 10) === b.acquiredAt.slice(0, 10);
  const days = a && b ? Math.round(Math.abs(Date.parse(a.acquiredAt) - Date.parse(b.acquiredAt)) / 86_400_000) : 0;

  return (
    <ScreenShell back={back} title="Comparison Studio" subtitle="Do these observations tell the same story?" place={place} railPath="/investigations">
      {selection && !invId && <p style={{ ...note, marginBottom: 14 }}>{selection.label} · {bboxArea(selection.bbox)} · {selection.origin === "user" ? "user-defined area" : "bounding box of the searched place, not its boundary"}</p>}

      {cmp && a && b && (
        <>
          <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginBottom: 14 }}>
            <Card side="A" cand={a} />
            <Card side="B" cand={b} />
          </div>
          <section aria-label="Observation timeline" style={{ ...shellCard, marginBottom: 14 }}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Observation timeline</h2>
            <p style={note}>A: {formatDate(a.acquiredAt)} · B: {formatDate(b.acquiredAt)}</p>
            <p style={note}>{sameDay ? "Both were acquired on the same day, possibly by different sensors." : `${days} day${days === 1 ? "" : "s"} apart. Change in between is not observed by either; a gap is not "unchanged".`}</p>
          </section>
        </>
      )}

      {invId ? (
        <div style={{ display: "grid", gap: 14 }}>
          {cmp && signedIn && <RegisterPair investigationId={invId} pair={cmp} />}
          <section aria-label="Overlay and compare" style={shellCard}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Overlay &amp; compare</h2>
            <p style={note}>Side-by-side viewers with independent legends, opacity and pixel inspection, from finished results of this investigation. Opacity is display only and does not change analytical values.</p>
            <ComparisonMapView investigationId={invId} />
          </section>
          <section aria-label="Area comparison and difference" style={shellCard}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Area comparison &amp; difference map</h2>
            <p style={note}>Processing jobs, the scientific compatibility verdict (with the reason for any refusal), the supported difference, common valid coverage, method, provenance and replay.</p>
            <ProcessingPanel investigationId={invId} />
          </section>
          <section aria-label="Key insights" style={shellCard}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Key insights</h2>
            <p style={note}>Insights are the verdicts and areas computed above, not written for you. An optical index and radar backscatter are different quantities and are not subtracted. Cloud in optical imagery can hide change; see the <Link to={screenPath("blind-spots", invId)} style={{ color: C.warn }}>Blind Spot Explorer</Link>.</p>
          </section>
        </div>
      ) : (
        <section aria-label="Quantitative comparison" style={shellCard}>
          <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Overlay, area comparison and difference map</h2>
          <button type="button" disabled aria-describedby="quant-reason" style={{ padding: "7px 12px", borderRadius: 8, border: `1px solid ${C.line}`, background: C.sel, color: C.muted, cursor: "not-allowed", fontFamily: "inherit" }}>
            Compare quantitatively
          </button>
          <p id="quant-reason" style={{ ...note, marginTop: 8 }}>Not available yet: {quantReason}</p>
          {selection && <SaveArea bbox={selection.bbox} label={selection.label} region={selection.region} isLoggedIn={signedIn} />}
        </section>
      )}

      <section style={{ ...darkCard, borderRadius: 14, marginTop: 14 }} aria-label="Something different">
        <h2 style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18 }}>Something different?</h2>
        <p style={{ fontSize: 12, margin: "0 0 8px" }}>Add your observation, annotation or question.</p>
        <Link to={screenPath("question-lab", invId)} style={{ color: C.paper, fontSize: 13 }}>Ask a question →</Link>
      </section>
    </ScreenShell>
  );
}
