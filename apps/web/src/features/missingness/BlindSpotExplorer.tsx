// Screen 04 Blind Spot Explorer (04-blindspot.jpg; prototype view 04), G18 restoration.
// Composition: Missing Map card with Coverage / Uncertainty / Observation gaps tabs and legend; "Why are
// there blind spots here?" (filled from the real assessment when there is one, else labelled general);
// "What might be missing?"; "Coverage at a glance" (class shares of area, NOT confidence: deviation from
// the mock's confidence rings, D-M06-3); "How could we observe better?". Exits: Many Ways of Knowing
// (05), Propose an observation (12, Screen 12 studio), Back.
// Coverage of the ticked scenes is computed on request, for guests too (D-UX-5); nothing is saved by arriving here.
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { MissingMap, MISSINGNESS_CLASSES, useLatestAssessment } from "./MissingMap";
import { TemporalAvailability } from "./TemporalAvailability";
import { LimitationsPanel } from "../limitations/components/LimitationsPanel";
import { AnnotationPanel } from "../annotations/components/AnnotationPanel";
import { SaveArea } from "../explore/pages/PlaceObservatoryPage";
import { C } from "../explore/pages/PlaceObservatoryPage";
import { card, darkCard, serif } from "../../shared/components/ScreenShell";
import { screenPath } from "../../shared/navigation";
import { useSession } from "../../shared/api/useSession";
import { scenesForArea, usePlaceSelection, type PlaceSelection } from "../../shared/map/placeSelection";
import { areaPolygon } from "../../shared/map/areaGeometry";
import { CoverageMap, PassTable, pct as share100, reasons, useCoverage, useNewestScenes } from "./SceneCoverage";
import { FindClearer, Findings, blindSpots, nextSteps } from "./Analysis";
import { Spinner } from "../../shared/components/Spinner";
import { ErrorMessage } from "../../shared/components/ErrorMessage";

type View = "coverage" | "uncertainty" | "gaps";
const VIEWS: Array<{ key: View; label: string }> = [
  { key: "coverage", label: "Coverage" }, { key: "uncertainty", label: "Uncertainty" }, { key: "gaps", label: "Observation gaps" },
];

// Typical limits of satellite observation, not findings about this place. "Investigate" opens Screen 05
// on that property (prototype 04: Investigate -> 05).
const MIGHT_BE_MISSING = [
  { t: "Water quality", d: "Not visible in satellite imagery.", prop: "water_quality" },
  { t: "Biodiversity", d: "Species and habitat health are not directly measured.", prop: "biodiversity" },
  { t: "Local use and change", d: "Human activity needs ground evidence.", prop: "land_use_change" },
];
const OBSERVE_BETTER = [
  "Use a higher-resolution observation (for example a drone)",
  "Add ground measurements (water quality, depth)",
  "Collect community observations (photos, field notes)",
  "Propose another observation approach",
];

const pct = (v: number) => `${(v * 100).toFixed(0)}%`;
const day = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });

function Ring({ share, color, label }: { share: number | null; color: string; label: string }) {
  const r = 28, c = 2 * Math.PI * r;
  return (
    <div style={{ textAlign: "center", fontSize: 12, color: C.body }}>
      <svg width={72} height={72} viewBox="0 0 72 72" role="img" aria-label={`${label}: ${share == null ? "unknown" : pct(share)} of the area`}>
        <circle cx={36} cy={36} r={r} fill="none" stroke={C.line} strokeWidth={7} />
        {share != null && <circle cx={36} cy={36} r={r} fill="none" stroke={color} strokeWidth={7} strokeDasharray={`${c * share} ${c}`} transform="rotate(-90 36 36)" />}
        <text x={36} y={40} textAnchor="middle" fontSize={14} fill={C.ink}>{share == null ? "—" : pct(share)}</text>
      </svg>
      <div>{label}</div>
    </div>
  );
}

function Panel({ title, id, children, style }: { title: string; id: string; children: ReactNode; style?: React.CSSProperties }) {
  return <section aria-labelledby={id} style={{ ...card, ...style }}><h2 id={id} style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 19, color: C.ink, fontWeight: 600 }}>{title}</h2>{children}</section>;
}

export function BlindSpotExplorer({ investigationId, aoiGeojson, hasAoi, selection }: {
  investigationId?: string; aoiGeojson: string | null | undefined; hasAoi: boolean; selection: PlaceSelection | null;
}) {
  const [view, setView] = useState<View>("coverage");
  const [wants, setWants] = useState<string[]>([]);
  const signedIn = useSession()?.authenticated === true;
  const { assessment, policy, acquiredAt } = useLatestAssessment(investigationId);
  // Scenes ticked on the place page (kept in memory): coverage is computed for them, saved area or not.
  const ticked = usePlaceSelection();
  const chosen = investigationId ? scenesForArea(ticked, aoiGeojson) : selection?.compare;
  const aoi = useMemo(() => investigationId ? (aoiGeojson ? JSON.parse(aoiGeojson) as { type: string; coordinates: unknown } : null)
    : selection ? areaPolygon({ bbox: selection.bbox, ring: selection.ring }) : null, [investigationId, aoiGeojson, selection]);
  const newest = useNewestScenes(aoi, !chosen?.length);
  const scenes = chosen?.length ? chosen : newest.scenes;
  const cov = useCoverage(aoi, scenes);
  const computed = !!aoi && scenes.length > 0;
  const share = (keys: string[]) => assessment?.class_share ? keys.reduce((a, k) => a + (assessment.class_share?.[k] ?? 0), 0) : null;
  const obscured = assessment?.class_share?.obscured as number | undefined;

  // Place-specific wording only where a computed result exists; otherwise the general text, labelled general.
  const why: Array<{ title: string; text: string; specific: boolean; to?: View }> = [
    { title: "Cloud cover", to: "coverage", specific: obscured != null,
      text: obscured != null ? `${pct(obscured)} of the area was obscured (cloud, shadow or cirrus) in the scene of ${acquiredAt ? day(acquiredAt) : "unknown date"}.`
        : "Optical imagery cannot see through cloud. Assess a scene to see which parts of this area were unusable." },
    { title: "Resolution limits", specific: false, text: "Nominal grid spacing is not effective resolution. Small features such as narrow channels or vegetation patches may be mixed with their surroundings, not seen." },
    { title: "Temporal gaps", to: "gaps", specific: false, text: "Between two acquisitions nothing is observed. A gap is not “unchanged”. The Observation gaps view computes the gaps for this area." },
    { title: "Sensor differences", specific: false, text: "Radar and optical sensors measure different properties (surface structure versus reflected light); a difference is not automatically disagreement." },
  ];
  const shares = {
    usable: share(["valid"]), limited: share(["obscured", "invalid_for_method", "unknown"]), unobserved: share(["nodata", "outside_footprint"]),
  };

  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <section aria-label="Missing Map" style={{ ...card, gridColumn: "span 2", padding: 12 }}>
          <div role="group" aria-label="Blind spot view" style={{ display: "flex", gap: 4, flexWrap: "wrap", marginBottom: 10 }}>
            {VIEWS.map((v) => (
              <button key={v.key} type="button" aria-pressed={view === v.key} onClick={() => setView(v.key)}
                style={{ padding: "6px 14px", borderRadius: 999, border: `1px solid ${C.line}`, cursor: "pointer", fontFamily: "inherit", fontSize: 13,
                  background: view === v.key ? C.ink : "transparent", color: view === v.key ? C.paper : C.ink }}>{v.label}</button>
            ))}
          </div>
          {!chosen?.length && aoi && (
            <p role="status" style={{ fontSize: 12, color: C.body, margin: "0 0 8px" }}>
              {newest.loading ? "Searching for the newest scenes of this area…"
                : computed ? `No scenes ticked, so this uses the newest the catalogue lists from the last ${newest.days} days. Tick scenes on the place page to choose your own.`
                : newest.failed ? "" : `The catalogue lists no scenes of this area in the last ${newest.days} days. That says nothing about the place.`}
              {newest.failed > 0 && ` ${newest.failed} of 3 catalogue searches failed, so some scenes may be missing.`}
            </p>
          )}
          {computed ? (
            <div style={{ display: "grid", gap: 14 }}>
              {cov.isLoading && <Spinner label={`Reading the cloud masks of ${scenes.length} scenes…`} />}
              {cov.error && <ErrorMessage error={cov.error} />}
              {cov.data && view === "coverage" && <CoverageMap data={cov.data} aoi={aoi!} layer="coverage" />}
              {cov.data && view === "uncertainty" && <CoverageMap data={cov.data} aoi={aoi!} layer="clear_looks" />}
              {cov.data && view === "gaps" && <PassTable data={cov.data} scenes={scenes} />}
              {investigationId && view === "gaps" && <TemporalAvailability investigationId={investigationId} hasAoi={hasAoi} />}
              {investigationId && view === "uncertainty" && <>
                <section><h3 style={{ fontSize: 15 }}>Contributed limitations</h3><LimitationsPanel investigationId={investigationId} /></section>
                <section><h3 style={{ fontSize: 15 }}>Dataset annotations</h3><AnnotationPanel investigationId={investigationId} /></section>
              </>}
              {investigationId && view === "coverage" && <details><summary style={{ cursor: "pointer", fontSize: 13, color: C.ink }}>Assessment of one registered scene</summary><MissingMap investigationId={investigationId} aoiGeojson={aoiGeojson} /></details>}
              {!investigationId && <SaveArea area={{ bbox: selection!.bbox, ring: selection!.ring }} label={selection!.label} region={selection!.region} isLoggedIn={signedIn} />}
            </div>
          ) : !investigationId ? (
            <div role="status" style={{ padding: 8, fontSize: 13, color: C.body }}>
              <p style={{ margin: "0 0 6px" }}><strong>Choose a place to see here what satellite scenes did and did not observe.</strong></p>
              <p style={{ margin: "0 0 6px" }}><strong>The Missing Map and observation gaps are computed for a saved area.</strong> Nothing has been computed for {selection?.label ?? "this place"} yet,
                so no coverage, gap or confidence figure is shown, and unknown is not shown as zero.</p>
              {selection
                ? <SaveArea area={{ bbox: selection.bbox, ring: selection.ring }} label={selection.label} region={selection.region} isLoggedIn={signedIn} />
                : <p>Choose a place on the <Link to="/map" style={{ color: C.warn }}>map</Link> first.</p>}
            </div>
          ) : (
            <>
              {view === "coverage" && <MissingMap investigationId={investigationId} aoiGeojson={aoiGeojson} />}
              {view === "gaps" && <TemporalAvailability investigationId={investigationId} hasAoi={hasAoi} />}
              {view === "uncertainty" && (
                <div style={{ display: "grid", gap: 14 }}>
                  <p style={{ fontSize: 12, margin: 0 }}>
                    Uncertainty recorded by people. Computed uncertainty appears as the “obscured”, “quality unknown” and “unusable”
                    classes in Coverage. No spatial uncertainty raster has been computed and no combined confidence score is offered.
                  </p>
                  <section><h3 style={{ fontSize: 15 }}>Contributed limitations</h3><LimitationsPanel investigationId={investigationId} /></section>
                  <section><h3 style={{ fontSize: 15 }}>Dataset annotations</h3><AnnotationPanel investigationId={investigationId} /></section>
                </div>
              )}
            </>
          )}
        </section>

        <div style={{ display: "grid", gap: 14 }}>
        <Panel title="Why are there blind spots here?" id="bse-why">
          <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 12 }}>
            {computed && cov.data && reasons(cov.data).map((w) => (
              <li key={w.title} style={{ fontSize: 13, color: C.body }}><strong style={{ color: C.ink }}>{w.title}</strong> <span style={{ fontSize: 10, color: C.ink }}>(this area)</span><div>{w.text}</div></li>
            ))}
            {!(computed && cov.data) && why.map((w) => (
              <li key={w.title} style={{ fontSize: 13, color: C.body }}>
                <strong style={{ color: C.ink }}>{w.title}</strong>{" "}
                <span style={{ fontSize: 10, color: w.specific ? C.ink : C.muted }}>{w.specific ? "(this area)" : "(general)"}</span>
                <div>{w.text}</div>
                {w.to && investigationId && <button type="button" onClick={() => setView(w.to!)} style={{ all: "unset", cursor: "pointer", color: C.warn, fontSize: 12 }}>Show in {w.to === "gaps" ? "Observation gaps" : "Coverage"} →</button>}
              </li>
            ))}
          </ul>
        </Panel>
        {computed && cov.data && (
          <Panel title="What next?" id="bse-next">
            <Findings items={[...blindSpots(cov.data).filter((f) => f.title === "Seen, but quality doubtful"), ...nextSteps(cov.data)]} empty="Nothing further is suggested by these rules." />
            {nextSteps(cov.data).some((f) => f.action === "find_clearer") && <div style={{ marginTop: 8 }}><FindClearer aoi={aoi!} have={scenes.map((s) => s.itemId)} /></div>}
          </Panel>
        )}
        </div>
      </div>

      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))" }}>
        <Panel title="What might be missing?" id="bse-missing">
          <p style={{ fontSize: 12, margin: "0 0 8px", color: C.muted }}>Typical limits of satellite observation, not findings about this place.</p>
          <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 8 }}>
            {MIGHT_BE_MISSING.map((m) => (
              <li key={m.t} style={{ fontSize: 12, color: C.body }}>
                <strong style={{ color: C.ink }}>{m.t}</strong> · {m.d}{" "}
                <Link to={`${screenPath("ways-of-knowing", investigationId)}?property=${m.prop}`} style={{ color: C.warn }}>Investigate →</Link>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title="Coverage at a glance" id="bse-glance">
          {computed && cov.data ? (
            <>
              <div style={{ display: "flex", gap: 10, justifyContent: "space-around" }}>
                <Ring share={cov.data.class_share.clear} color="#009E73" label="Seen clearly" />
                <Ring share={cov.data.class_share.radar_only + cov.data.class_share.obscured} color={cov.data.class_share.radar_only > cov.data.class_share.obscured ? "#7B61B8" : "#56B4E9"} label="Cloud, or radar only" />
                <Ring share={cov.data.class_share.not_observed} color="#BDBDBD" label="Not observed" />
              </div>
              <p style={{ fontSize: 11, color: C.muted, margin: "8px 0 0" }}>
                Shares of your area across {scenes.length} scenes, not a confidence score.{cov.data.class_share.not_assessed > 0 && ` ${share100(cov.data.class_share.not_assessed)} was not assessed because a scene could not be read.`}
              </p>
            </>
          ) : assessment ? (
            <>
              <div style={{ display: "flex", gap: 10, justifyContent: "space-around" }}>
                <Ring share={shares.usable} color={MISSINGNESS_CLASSES[0].color} label="Usable for the method" />
                <Ring share={shares.limited} color={MISSINGNESS_CLASSES[2].color} label="Obscured, unusable or unknown" />
                <Ring share={shares.unobserved} color={MISSINGNESS_CLASSES[5].color} label="Not observed" />
              </div>
              <p style={{ fontSize: 11, color: C.muted, margin: "8px 0 0" }}>
                Shares of this area in one scene ({policy?.id}, {policy?.validation === "NOT_VALIDATED" ? "not validated" : policy?.validation}). Not a confidence score; “usable” is not “everything there was detected”.
              </p>
            </>
          ) : <p role="status" style={{ fontSize: 12, color: C.body, margin: 0 }}>Unavailable: no scene has been assessed for this area. Nothing is assumed.</p>}
        </Panel>

        <Panel title="How could we observe this better?" id="bse-better">
          <ul style={{ margin: "0 0 10px", padding: 0, listStyle: "none", display: "grid", gap: 6 }}>
            {OBSERVE_BETTER.map((o) => (
              <li key={o}><label style={{ fontSize: 12, color: C.body }}>
                <input type="checkbox" checked={wants.includes(o)} onChange={(e) => setWants(e.target.checked ? [...wants, o] : wants.filter((x) => x !== o))} /> {o}
              </label></li>
            ))}
          </ul>
          <Link to={investigationId ? "/proposals/new" : "/map"}
            style={{ display: "inline-block", ...darkCard, padding: "9px 16px", borderRadius: 10, textDecoration: "none", fontSize: 13 }}>
            Propose an observation →
          </Link>
          {!investigationId && <p style={{ fontSize: 11, color: C.muted }}>Proposals belong to a saved investigation; save the area first.</p>}
        </Panel>
      </div>

      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <Link to={screenPath("ways-of-knowing", investigationId)} style={{ ...darkCard, padding: "10px 18px", borderRadius: 10, textDecoration: "none", fontSize: 14 }}>Many ways of knowing →</Link>
        {investigationId && <Link to={`/investigations/${investigationId}?tab=blind-spots`} style={{ padding: "10px 18px", color: C.warn, fontSize: 13 }}>Record a limitation →</Link>}
      </div>
    </div>
  );
}
