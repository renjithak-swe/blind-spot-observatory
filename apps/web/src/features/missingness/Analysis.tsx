/**
 * What the chosen scenes show, cannot show, and what to try next, as computed by the coverage service.
 * Every sentence keeps its rule and source records one click away. No score.
 */
import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { apiFetch } from "../../shared/api/client";
import { discoveryApi } from "../discovery/api";
import { useSceneView } from "../explore/components/AreaPicture";
import type { CompareCandidate } from "../../shared/map/placeSelection";
import { C } from "../../shared/theme";
import { formatDate, platformName } from "../explore/pages/PlaceObservatoryPage";
import { pct, sensorOf, type Coverage, type Finding } from "./SceneCoverage";

type Aoi = { type: string; coordinates: unknown };
const note: React.CSSProperties = { margin: 0, fontSize: 12, lineHeight: 1.55, color: C.body };

export function Findings({ items, empty }: { items: Finding[]; empty?: string }) {
  if (!items.length) return empty ? <p style={note}>{empty}</p> : null;
  return (
    <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
      {items.map((f) => (
        <li key={f.title} style={note}>
          <strong style={{ color: C.ink }}>{f.title}</strong>
          <div>{f.text}</div>
          <details>
            <summary style={{ cursor: "pointer", fontSize: 11, color: C.muted }}>How this was worked out</summary>
            <div style={{ fontSize: 11, color: C.muted, overflowWrap: "anywhere" }}>
              {f.rule}{f.epistemic_class && ` Class: ${f.epistemic_class.toLowerCase()} from the quality masks.`}
              {f.records.length > 0 && ` Records: ${f.records.join(", ")}.`}
            </div>
          </details>
        </li>
      ))}
    </ul>
  );
}

const of = (data: Coverage, kind: Finding["kind"]) => data.findings.filter((f) => f.kind === kind);
export const insights = (d: Coverage) => of(d, "insight");
export const blindSpots = (d: Coverage) => of(d, "blind_spot");
export const nextSteps = (d: Coverage) => of(d, "next");

/** Mockup 03a "Area comparison": how much of the area each date saw. The denominator is your area. */
export function AreaRings({ data }: { data: Coverage }) {
  const r = 24, c = 2 * Math.PI * r;
  return (
    <>
      <div style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
        {data.passes.map((p) => (
          <div key={`${p.satellite}-${p.date}`} style={{ textAlign: "center", fontSize: 11, color: C.body }}>
            <svg width={62} height={62} viewBox="0 0 62 62" role="img" aria-label={`${p.satellite} ${p.date}: ${pct(p.clear_share)} of your area ${p.sensor === "sentinel1" ? "covered by radar" : "seen clearly"}`}>
              <circle cx={31} cy={31} r={r} fill="none" stroke={C.line} strokeWidth={6} />
              <circle cx={31} cy={31} r={r} fill="none" stroke={p.sensor === "sentinel1" ? "#7B61B8" : "#009E73"} strokeWidth={6} strokeDasharray={`${c * p.clear_share} ${c}`} transform="rotate(-90 31 31)" />
              <text x={31} y={35} textAnchor="middle" fontSize={13} fill={C.ink}>{pct(p.clear_share)}</text>
            </svg>
            <div>{p.satellite}<br />{formatDate(`${p.date}T00:00:00Z`)}</div>
          </div>
        ))}
      </div>
      <p style={{ ...note, fontSize: 11, color: C.muted, marginTop: 8 }}>Share of your area each date saw clearly (green) or covered by radar (purple). Vegetation or water amounts are not shown here: they need a computed product.</p>
    </>
  );
}

export function PairTable({ data }: { data: Coverage }) {
  if (!data.pairs.length) return <p style={note}>Two observations from different dates or sensors are needed to compare.</p>;
  const th: React.CSSProperties = { textAlign: "left", padding: "4px 6px", borderBottom: `1px solid ${C.line}` };
  const td: React.CSSProperties = { padding: "4px 6px", verticalAlign: "top" };
  return (
    <div style={{ overflowX: "auto" }}>
      <table aria-label="Which pairs can be compared" style={{ width: "100%", fontSize: 12, color: C.ink, borderCollapse: "collapse" }}>
        <thead><tr>{["Pair", "NDVI difference", "Area both saw clearly"].map((h) => <th key={h} scope="col" style={th}>{h}</th>)}</tr></thead>
        <tbody>{data.pairs.map((p) => (
          <tr key={`${p.a}-${p.b}`}>
            <td style={td}>{p.a_label} and {p.b_label}</td>
            <td style={td}>{p.can_subtract ? "Allowed: same method and grid" : `No: ${p.reasons.join("; ")}`}</td>
            <td style={td}>{p.common_clear_share == null ? "does not apply" : pct(p.common_clear_share)}</td>
          </tr>))}
        </tbody>
      </table>
    </div>
  );
}

function Layer({ c, aoi, side, style }: { c: CompareCandidate; aoi: Aoi; side: string; style: React.CSSProperties }) {
  const { url, isError } = useSceneView(c.collection, c.itemId, aoi);
  if (isError) return <p role="status" style={{ ...note, ...style, padding: 12 }}>No picture for {side} right now.</p>;
  return url ? <img src={url} alt={`Overlay layer ${side}`} style={{ ...style, width: "100%", height: "100%", objectFit: "fill" }} /> : null;
}

/** Mockup 03a "Overlay & compare": swipe or fade one picture over another. Display only. */
export function PictureOverlay({ scenes, aoi }: { scenes: CompareCandidate[]; aoi: Aoi }) {
  const [a, setA] = useState(0);
  const [b, setB] = useState(1);
  const [mode, setMode] = useState<"swipe" | "opacity">("swipe");
  const [at, setAt] = useState(50);
  const name = (c: CompareCandidate, i: number) => `${String.fromCharCode(65 + i)}: ${platformName(c.item)} ${formatDate(c.acquiredAt)}`;
  const pickA = Math.min(a, scenes.length - 1), pickB = Math.min(b, scenes.length - 1);
  const select = (label: string, value: number, set: (n: number) => void) => (
    <label style={{ ...note, display: "flex", gap: 6, alignItems: "center" }}>{label}
      <select value={value} onChange={(e) => set(Number(e.target.value))}>{scenes.map((c, i) => <option key={c.itemId} value={i}>{name(c, i)}</option>)}</select>
    </label>
  );
  const abs: React.CSSProperties = { position: "absolute", inset: 0 };
  return (
    <div style={{ display: "grid", gap: 8 }}>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        {select("Underneath", pickA, setA)}{select("On top", pickB, setB)}
        <div role="group" aria-label="Compare mode" style={{ display: "flex", gap: 4 }}>
          {(["swipe", "opacity"] as const).map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)} style={{ padding: "4px 12px", borderRadius: 999, border: `1px solid ${C.line}`, cursor: "pointer", fontFamily: "inherit", fontSize: 12, background: mode === m ? C.ink : "transparent", color: mode === m ? C.paper : C.ink }}>{m === "swipe" ? "Swipe" : "Fade"}</button>
          ))}
        </div>
      </div>
      <div style={{ position: "relative", width: "100%", maxWidth: 620, aspectRatio: "1 / 1", background: "#1A3A2C", borderRadius: 8, overflow: "hidden" }}>
        <Layer c={scenes[pickA]} aoi={aoi} side="underneath" style={abs} />
        <Layer c={scenes[pickB]} aoi={aoi} side="on top" style={{ ...abs, ...(mode === "swipe" ? { clipPath: `inset(0 ${100 - at}% 0 0)` } : { opacity: at / 100 }) }} />
        {mode === "swipe" && <div aria-hidden="true" style={{ position: "absolute", top: 0, bottom: 0, left: `${at}%`, width: 2, background: "#fff" }} />}
      </div>
      <label style={{ ...note, display: "flex", gap: 8, alignItems: "center", maxWidth: 620 }}>{mode === "swipe" ? "Swipe position" : "Top picture strength"}
        <input type="range" min={0} max={100} value={at} onChange={(e) => setAt(Number(e.target.value))} style={{ flex: 1 }} />{at}%
      </label>
      <p style={{ ...note, fontSize: 11, color: C.muted }}>For looking only. A visible difference can come from the sensor, the light or cloud as much as from the ground.</p>
    </div>
  );
}

const ENOUGH = 0.8, BATCH = 8, BATCHES = 3, LOOKBACK_DAYS = 365;
interface Clearer { best: { share: number; scenes: CompareCandidate[] } | null; checked: number; unread: number; back: string | null }

/** Walks back through the other optical scenes of the past year, three coverage reads at most, until one saw the area. */
export function FindClearer({ aoi, have, onUse }: { aoi: Aoi; have: string[]; onUse?: (c: CompareCandidate[]) => void }) {
  const search = useMutation({
    mutationFn: async (): Promise<Clearer> => {
      const end = new Date(), start = new Date(end.getTime() - LOOKBACK_DAYS * 86_400_000);
      const day = (d: Date) => d.toISOString().slice(0, 10);
      const found = (await Promise.all(["sentinel2_l2a_collection1", "landsat_c2_l2"].map((collection) => discoveryApi.search({
        provider: "earth_search", collection, aoi: aoi as unknown as Record<string, unknown>,
        datetime: { start: `${day(start)}T00:00:00Z`, end: `${day(end)}T23:59:59Z` }, maxItems: 100,
      })))).flatMap((r) => r.items).filter((i) => !have.includes(i.provider_item_id))
        .sort((x, y) => y.acquired_at.localeCompare(x.acquired_at)).slice(0, BATCH * BATCHES);
      let checked = 0, unread = 0;
      let best = null as Clearer["best"];
      for (let i = 0; i < found.length; i += BATCH) {
        const batch = found.slice(i, i + BATCH);
        const cov = await apiFetch<Coverage>("/api/v1/coverage", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ aoi, scenes: batch.map((s) => ({ sensor: sensorOf(s.collection_id), item_id: s.provider_item_id })) }) });
        checked += batch.length - cov.not_read.length;
        unread += cov.not_read.length;
        for (const p of cov.passes) {
          // Every tile of the pass: one alone would show less than the share quoted for it.
          const items = batch.filter((s) => p.item_ids.includes(s.provider_item_id));
          if (items.length && (!best || p.clear_share > best.share))
            best = { share: p.clear_share, scenes: items.map((item) => ({ provider: item.provider_id, collection: item.collection_id, itemId: item.provider_item_id, acquiredAt: item.acquired_at, item })) };
        }
        if (best && best.share >= ENOUGH) break;
      }
      return { best, checked, unread, back: found.length ? found[checked + unread - 1].acquired_at : null };
    },
  });
  const r = search.data;
  return (
    <div style={{ display: "grid", gap: 6 }}>
      <button type="button" disabled={search.isPending} onClick={() => search.mutate()} style={{ justifySelf: "start", padding: "6px 12px", borderRadius: 8, border: `1px solid ${C.line}`, background: "transparent", color: C.ink, cursor: "pointer", fontFamily: "inherit", fontSize: 12 }}>
        {search.isPending ? "Checking other scenes…" : "Find a clearer date"}
      </button>
      {search.error && <p role="alert" style={note}>Other scenes could not be checked right now. This says nothing about the place.</p>}
      {r && (r.best && r.best.share > 0
        ? <p role="status" style={note}>Best found: {platformName(r.best.scenes[0].item)} on {formatDate(r.best.scenes[0].acquiredAt)} saw {pct(r.best.share)} of your area clearly. Checked {r.checked} other scene records back to {formatDate(r.back!)}.{r.unread > 0 && ` ${r.unread} more could not be read.`}
          {onUse && <> <button type="button" onClick={() => onUse(r.best!.scenes)} style={{ all: "unset", cursor: "pointer", color: C.warn }}>Add it to the comparison →</button></>}</p>
        : <p role="status" style={note}>{r.checked ? `None of ${r.checked} other scene records read, back to ${formatDate(r.back!)}, saw your area. Earlier ones were not checked.` : r.unread ? "" : "No other scenes are listed for the past year."}{r.unread > 0 && ` ${r.unread} could not be read, so what they saw is unknown.`}</p>)}
    </div>
  );
}
