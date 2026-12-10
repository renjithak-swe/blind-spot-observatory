/**
 * ComparisonStudioPage — Screen 03a (03a-comparison.jpg), D-VS-1 slice D.
 * Two to eight catalogue observations chosen on the Place Observatory, shown side by side as provider metadata and
 * display-only quicklooks. Nothing here is computed: quantitative comparison (difference, area
 * statistics, verdict) needs registered evidence in a saved investigation, so it is disabled with
 * its reason. Nothing is registered or saved unless the person asks (SaveArea).
 */
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { processingApi } from "../../processing/api";
import { evidenceApi } from "../../evidence/api";
import { ProcessingPanel } from "../../processing/components/ProcessingPanel";
import { ComparisonMapView } from "../../processing/components/ComparisonMapView";
import { ScreenShell, card as shellCard, darkCard, serif } from "../../../shared/components/ScreenShell";
import { useScreenContext } from "../../../shared/hooks/useScreenContext";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";
import { screenPath } from "../../../shared/navigation";
import { usePlaceSelection, type CompareCandidate, scenesForArea, setPlaceSelection } from "../../../shared/map/placeSelection";
import { itemThumbnailUrl } from "../../discovery/thumbnailPolicy";
import { CandidatePassport } from "../../evidence/components/SensorPassport";
import { useSession } from "../../../shared/api/useSession";
import { AreaPicture } from "../components/AreaPicture";
import { AreaRings, FindClearer, Findings, PairTable, PictureOverlay, blindSpots, insights, nextSteps } from "../../missingness/Analysis";
import { pct, useCoverage, type Pass } from "../../missingness/SceneCoverage";
import { Spinner } from "../../../shared/components/Spinner";
import { areaLabel, areaPolygon, type Area } from "../../../shared/map/areaGeometry";
import { SaveArea, C, formatDate, platformName, sceneCloud, note } from "./PlaceObservatoryPage";

function Card({ side, cand, area, seen }: { side: string; cand: CompareCandidate; area?: Area; seen?: Pass }) {
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  const thumb = itemThumbnailUrl(cand.item);
  const instrument = cand.item.instrument.value == null ? "unknown" : String(cand.item.instrument.value);
  const quicklook = <>
      <div style={{ background: C.ink, minHeight: 180, display: "flex", alignItems: "center", justifyContent: "center" }}>
        {thumb && !failed
          ? <img src={thumb} alt={`Provider quicklook of observation ${side}: whole scene`} referrerPolicy="no-referrer" onError={() => setFailed(true)} style={{ width: "100%", maxHeight: 280, objectFit: "cover" }} />
          : <span role="img" aria-label="Quicklook unavailable" style={{ color: C.muted, fontSize: 12 }}>Quicklook unavailable</span>}
      </div>
      {thumb && !failed && <p style={{ ...note, padding: "6px 14px 0", color: C.muted }}>Provider quicklook: whole scene, display only, not evidence.</p>}
  </>;
  return (
    <section aria-label={`Observation ${side}`} style={{ flex: 1, minWidth: 260, background: C.paper, border: `1px solid ${C.line}`, borderRadius: 12, overflow: "hidden" }}>
      <header style={{ padding: "12px 14px", borderBottom: `1px solid ${C.line}` }}>
        <div style={{ fontSize: 10, color: C.muted, letterSpacing: "0.08em" }}>OBSERVATION {side}</div>
        <h2 style={{ margin: "2px 0", fontFamily: "'Playfair Display', Georgia, serif", fontSize: 20, color: C.ink }}>{platformName(cand.item)}</h2>
        <div style={{ fontSize: 11, color: C.body }}>{formatDate(cand.acquiredAt)} · instrument {instrument}</div>
        <div style={{ fontSize: 11, color: C.body }}>Scene cloud: {sceneCloud(cand.item)}{typeof cand.item.scene_cloud_cover.value === "number" && " (scene-wide, not this area)"}</div>
        {seen && <div style={{ fontSize: 11, color: C.ink, fontWeight: 600 }}>
          {seen.sensor === "sentinel1" ? `Radar covers ${pct(seen.clear_share)} of your area` : `Over your area: ${pct(seen.clear_share)} clear, ${pct(seen.obscured_share)} cloud or shadow, ${pct(seen.outside_share)} not covered`}
          {seen.item_ids.length > 1 && ` (${seen.item_ids.length} tiles of one pass together)`}
        </div>}
      </header>
      {area
        ? <AreaPicture collection={cand.collection} itemId={cand.itemId} aoi={areaPolygon(area)} side={side} fallback={thumb ? quicklook : undefined} />
        : quicklook}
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

// Registers the compared observations as evidence of a saved investigation and computes NDVI for the
// optical ones: one explicit press. Each scene has its own result: one failure never hides the others.
function RegisterSet({ investigationId, aoiId, set }: { investigationId: string; aoiId?: string; set: CompareCandidate[] }) {
  const qc = useQueryClient();
  const run = useMutation({
    mutationFn: async () => {
      const out: { c: CompareCandidate; experiment?: string; error?: unknown }[] = [];
      for (const c of set) {
        try {
          const ev = await evidenceApi.register(investigationId, { provider: c.provider, collection: c.collection, provider_item_id: c.itemId });
          if (c.collection.startsWith("sentinel_1") || !aoiId) { out.push({ c }); continue; }
          const landsat = c.collection.startsWith("landsat");
          const exp = await processingApi.createExperiment({
            investigation_id: investigationId, name: `NDVI ${platformName(c.item)} ${formatDate(c.acquiredAt)}`.slice(0, 200),
            operation_name: landsat ? "landsat_ndvi" : "sentinel2_ndvi", operation_version: landsat ? "1.0.0" : "2.0.0",
            parameters: { cloud_mask_policy: "strict" }, aoi_version_id: aoiId,
            inputs: [{ evidence_version_id: ev.evidence_version_id, input_role: "SCENE", input_order: 0 }],
          });
          await processingApi.queueJob(exp.experiment_id);
          out.push({ c, experiment: exp.experiment_id });
        } catch (error) { out.push({ c, error }); }
      }
      return out;
    },
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: ["investigation-evidence", investigationId] });
      void qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] });
    },
  });
  const failed = run.data?.filter((r) => r.error) ?? [];
  const optical = set.filter((c) => !c.collection.startsWith("sentinel_1")).length;
  return (
    <section aria-labelledby="cs-reg" style={shellCard}>
      <h2 id="cs-reg" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>Bring these {set.length} observations into the analysis</h2>
      <p style={note}>One press records each scene as evidence of this investigation and computes NDVI (vegetation greenness) over your area for the {optical} optical scene{optical === 1 ? "" : "s"}. Radar has no NDVI. Nothing happens until you press.</p>
      <button type="button" style={{ ...darkCard, padding: "9px 16px", borderRadius: 10, cursor: "pointer", fontFamily: "inherit" }} disabled={!aoiId || run.isPending || (run.isSuccess && failed.length === 0)} onClick={() => run.mutate()}>
        {run.isPending ? "Registering and starting…" : run.isSuccess ? (failed.length ? "Retry" : "Started") : `Register and compute NDVI`}
      </button>
      {!aoiId && <p style={note}>This investigation has no area yet, so nothing can be computed.</p>}
      {run.isSuccess && failed.length > 0 && (
        <div role="alert" style={{ ...note, color: "#9B4E2F" }}>
          Not done for {failed.length} of {set.length}: {failed.map((r) => `${formatDate(r.c.acquiredAt)} (${r.error instanceof Error ? r.error.message : "failed"})`).join("; ")}
        </div>
      )}
      {run.data && <NdviResults investigationId={investigationId} started={run.data.filter((r) => r.experiment)} />}
      {run.error && <ErrorMessage error={run.error} />}
    </section>
  );
}

function NdviResults({ investigationId, started }: { investigationId: string; started: { c: CompareCandidate; experiment?: string }[] }) {
  const jobs = useQuery({ queryKey: ["processing-jobs", investigationId], queryFn: () => processingApi.listJobs(investigationId), refetchInterval: 4000 });
  const status = (id: string) => jobs.data?.find((j) => j.experiment_id === id)?.status ?? "QUEUED";
  const results = useQueries({ queries: started.map((s) => ({
    queryKey: ["manifest", s.experiment], queryFn: () => processingApi.getManifest(s.experiment!), enabled: status(s.experiment!) === "SUCCEEDED" })) });
  if (!started.length) return null;
  return (
    <table aria-label="NDVI results" style={{ width: "100%", fontSize: 12, color: C.ink, borderCollapse: "collapse", marginTop: 10 }}>
      <thead><tr>{["Scene", "State", "Mean NDVI", "Usable share of area"].map((h) => <th key={h} scope="col" style={{ textAlign: "left", padding: "4px 6px", borderBottom: `1px solid ${C.line}` }}>{h}</th>)}</tr></thead>
      <tbody>{started.map((s, i) => {
        const st = results[i].data?.manifest.method?.statistics;
        return (
          <tr key={s.experiment}>
            <td style={{ padding: "4px 6px" }}>{platformName(s.c.item)} · {formatDate(s.c.acquiredAt)}</td>
            <td style={{ padding: "4px 6px" }}>{status(s.experiment!).toLowerCase()}</td>
            <td style={{ padding: "4px 6px" }}>{st?.ndvi ? st.ndvi.mean_area_weighted.toFixed(2) : st ? "no usable pixels" : "…"}</td>
            <td style={{ padding: "4px 6px" }}>{st?.usable_coverage != null ? `${Math.round(st.usable_coverage * 100)}%` : "…"}</td>
          </tr>);
      })}</tbody>
    </table>
  );
}

const h2: React.CSSProperties = { margin: "0 0 8px", fontSize: 15, fontFamily: serif, color: C.ink };

// Comparison Studio. Guest: read-only metadata + quicklooks (nothing computed). Saved investigation
// (/investigations/:id/compare): the analytical experience in the same screen: viewers, opacity,
// legends, verdict, difference, coverage, pixel inspection, method, provenance, replay, job states.
export function ComparisonStudioPage() {
  const ctx = useScreenContext();
  const navigate = useNavigate();
  const selection = usePlaceSelection();
  const session = useSession();
  const invId = ctx.investigationId;
  const cmp = invId ? scenesForArea(selection, ctx.aoiGeojson) : selection?.compare;
  const aoi = invId ? (ctx.aoiGeojson ? JSON.parse(ctx.aoiGeojson) as { type: string; coordinates: unknown } : null)
    : selection ? areaPolygon({ bbox: selection.bbox, ring: selection.ring }) : null;
  const cov = useCoverage(aoi, cmp);
  const selArea: Area = { bbox: selection?.bbox ?? { w: 0, s: 0, e: 0, n: 0 }, ring: selection?.ring };
  const signedIn = session?.authenticated === true;
  const back = invId ? { to: `/investigations/${invId}`, label: "Back to the investigation" } : { to: "/explore/place", label: "Back to the place" };

  if (!cmp && !invId) {
    return (
      <ScreenShell back={{ to: "/map", label: "Back to the map" }} title="Comparison Studio" subtitle="Do these observations tell the same story?">
        <p role="status" style={note}>No observations are chosen. The choice is held in memory only and is lost on reload.</p>
        <Link to="/explore/place" style={{ color: C.warn, fontSize: 13 }}>Choose 2 to 8 observations on the place page →</Link>
      </ScreenShell>
    );
  }

  const place = ctx.label ? { label: ctx.label, detail: selection && !invId ? areaLabel(selArea) : undefined } : undefined;
  const quantReason = signedIn
    ? "Difference, area statistics and verdict need these scenes registered as evidence in a saved investigation. Save the area below, then open this studio from it."
    : "Difference, area statistics and verdict need registered evidence in a saved investigation. Sign in and save the area to run them.";
  const set = cmp && cmp.length >= 2 ? cmp : undefined;
  const letter = (i: number) => String.fromCharCode(65 + i);
  const hasLandsat = !!set?.some((c) => c.collection.startsWith("landsat"));
  const mixed = hasLandsat && !!set?.some((c) => c.collection.startsWith("sentinel2"));
  const hasRadar = !!set?.some((c) => c.collection.startsWith("sentinel_1"));
  const byTime = set ? set.map((c, i) => ({ c, l: letter(i) })).sort((x, y) => x.c.acquiredAt.localeCompare(y.c.acquiredAt)) : [];
  const spanDays = byTime.length ? Math.round((Date.parse(byTime[byTime.length - 1].c.acquiredAt) - Date.parse(byTime[0].c.acquiredAt)) / 86_400_000) : 0;

  const addScene = (scenes: CompareCandidate[]) => selection && setPlaceSelection({ ...selection, compare: [...(cmp ?? []), ...scenes].slice(-8) });
  const aside = set && aoi && (
    <aside aria-label="Analysis" style={{ flex: "1 1 260px", maxWidth: 340, display: "grid", gap: 14, alignContent: "start" }}>
      {cov.isLoading && <Spinner label="Reading what each scene saw of your area…" />}
      {cov.error && <p role="alert" style={note}>The scenes' quality masks could not be read, so there is no analysis. This says nothing about the place.</p>}
      {cov.data && <>
        <section aria-label="Key insights" style={shellCard}><h2 style={h2}>Key insights</h2><Findings items={insights(cov.data)} empty="Nothing could be concluded from these scenes." /></section>
        <section aria-label="Possible blind spots" style={shellCard}><h2 style={h2}>Possible blind spots</h2><Findings items={blindSpots(cov.data)} empty="None found by these rules. That is not proof there are none." />
          <Link to={screenPath("blind-spots", invId)} style={{ color: C.warn, fontSize: 12 }}>See them on the map →</Link></section>
        <section aria-label="What next" style={shellCard}><h2 style={h2}>What next?</h2>
          <Findings items={nextSteps(cov.data)} empty="Register and compute the comparable pair." />
          {nextSteps(cov.data).some((f) => f.action === "find_clearer") && <div style={{ marginTop: 8 }}><FindClearer aoi={aoi} have={cmp!.map((s) => s.itemId)} onUse={selection ? addScene : undefined} /></div>}
          <p style={{ ...note, marginTop: 8 }}><Link to={screenPath("ways-of-knowing", invId)} style={{ color: C.warn }}>What else could answer your question →</Link></p></section>
      </>}
    </aside>
  );

  return (
    <ScreenShell back={back} title="Comparison Studio" subtitle="Do these observations tell the same story?" place={place} railPath="/investigations">
      {selection && !invId && <p style={{ ...note, marginBottom: 14 }}>{selection.label} · {areaLabel(selArea)} · {selection.origin === "user" ? "user-defined area" : "default area around the centre of the searched place, not its boundary"}</p>}

      <div style={{ display: "flex", gap: 14, flexWrap: "wrap", alignItems: "flex-start" }}>
      <div style={{ flex: "999 1 640px", minWidth: 0 }}>
      {set && (
        <>
          <p style={{ margin: "0 0 14px" }}><Link to={screenPath("blind-spots", invId)} style={{ color: C.warn, fontSize: 13 }}>What did these {set.length} scenes miss? Open the Blind Spot Explorer →</Link></p>
          {hasRadar && <p role="note" style={{ ...note, marginBottom: 14 }}>Radar and optical pictures show different things: radar echoes from surface structure, not colour. A difference between them is expected and is not a change on the ground. No radar measurement is computed.</p>}
          {hasLandsat && (
            <p role="note" style={{ ...note, marginBottom: 14 }}>
              {mixed ? "Sentinel-2 (10 m nominal grid) and Landsat (30 m nominal grid) are different instruments. Compare their dates, cloud and sensor passports; a visible difference may come from the sensor, not the ground. " : ""}
              The pictures are for looking only. NDVI needs a registered scene, and Sentinel-2 and Landsat NDVI are never subtracted from each other.
            </p>
          )}
          <div style={{ display: "flex", gap: 14, flexWrap: "wrap", marginBottom: 14 }}>
            {set.map((c, i) => <Card key={c.itemId} side={letter(i)} cand={c} area={selection ? selArea : undefined} seen={cov.data?.passes.find((p) => p.item_ids.includes(c.itemId))} />)}
          </div>
          <section aria-label="Observation timeline" style={{ ...shellCard, marginBottom: 14 }}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Observation timeline</h2>
            <p style={note}>{byTime.map(({ c, l }) => `${l}: ${formatDate(c.acquiredAt)}`).join(" · ")}</p>
            <p style={note}>{spanDays === 0 ? "All were acquired on the same day, possibly by different sensors." : `${spanDays} day${spanDays === 1 ? "" : "s"} from the first to the last. Change in between is not observed by any of them; a difference between two of them is not yet an explanation.`}</p>
          </section>
        </>
      )}

      {cov.data && (
        <section aria-label="Area comparison" style={{ ...shellCard, marginBottom: 14 }}>
          <h2 style={h2}>Area comparison: how do the observations differ?</h2>
          <AreaRings data={cov.data} />
          <div style={{ marginTop: 12 }}><PairTable data={cov.data} /></div>
        </section>
      )}
      {set && aoi && (
        <section aria-label="Overlay two pictures" style={{ ...shellCard, marginBottom: 14 }}>
          <h2 style={h2}>Overlay two pictures</h2>
          <PictureOverlay scenes={set} aoi={aoi} />
        </section>
      )}

      {invId ? (
        <div style={{ display: "grid", gap: 14 }}>
          {set && signedIn && <RegisterSet investigationId={invId} aoiId={ctx.inv?.aoi?.id} set={set} />}
          <section aria-label="Overlay and compare" style={shellCard}>
            <h2 style={h2}>Computed layers</h2>
            <p style={note}>Side-by-side viewers with independent legends, opacity and pixel inspection, from finished results of this investigation. Opacity is display only and does not change analytical values.</p>
            <ComparisonMapView investigationId={invId} />
          </section>
          <section aria-label="Area comparison and difference" style={shellCard}>
            <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Area comparison &amp; difference map</h2>
            <p style={note}>Processing jobs, the scientific compatibility verdict (with the reason for any refusal), the supported difference, common valid coverage, method, provenance and replay.</p>
            <ProcessingPanel investigationId={invId} />
          </section>
        </div>
      ) : (
        <section aria-label="Quantitative comparison" style={shellCard}>
          <h2 style={{ margin: "0 0 6px", fontSize: 15, fontFamily: serif, color: C.ink }}>Overlay, area comparison and difference map</h2>
          <button type="button" disabled aria-describedby="quant-reason" style={{ padding: "7px 12px", borderRadius: 8, border: `1px solid ${C.line}`, background: C.sel, color: C.muted, cursor: "not-allowed", fontFamily: "inherit" }}>
            Compare quantitatively
          </button>
          <p id="quant-reason" style={{ ...note, marginTop: 8 }}>Not available yet: {quantReason}</p>
          <p style={note}>Even with many observations chosen, a difference is computed from two scenes at a time, and only when they measure the same thing.</p>
          {selection && <SaveArea area={selArea} label={selection.label} region={selection.region} isLoggedIn={signedIn} onSaved={(id) => navigate(screenPath("compare", id))} />}
        </section>
      )}

      </div>
      {aside}
      </div>

      <section style={{ ...darkCard, borderRadius: 14, marginTop: 14 }} aria-label="Something different">
        <h2 style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18 }}>Something different?</h2>
        <p style={{ fontSize: 12, margin: "0 0 8px" }}>Add your observation, annotation or question.</p>
        <Link to={screenPath("question-lab", invId)} style={{ color: C.paper, fontSize: 13 }}>Ask a question →</Link>
      </section>
    </ScreenShell>
  );
}
