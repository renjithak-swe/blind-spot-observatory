// Screen 05 Many Ways of Knowing (05-redesign-storyboard.jpg; prototype view 05), G18 restoration.
// A question-centred view: the question (or none: it is optional), five pathway cards (remote sensing,
// field measurements, ecological knowledge, situated knowledge, creative inquiry) each with an honest
// availability badge and its registry methods, and "What remains unanswered?". Deterministic, no AI.
// Inputs actually used are listed from the API (observable property, registered evidence count,
// connected-source configuration); temporal gaps and missingness shares are NOT inputs, and it says so.
import { Unanswered } from "../missingness/Unanswered";
import { areaPolygon } from "../../shared/map/areaGeometry";
import { scenesForArea, usePlaceSelection } from "../../shared/map/placeSelection";
import { useState, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { questionsApi, type MethodEntry, type Pathway } from "./api";
import { useScreenContext } from "../../shared/hooks/useScreenContext";
import { ScreenShell, card, darkCard, serif } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { C } from "../explore/pages/PlaceObservatoryPage";
import { screenPath } from "../../shared/navigation";
import { useQuestionDraft } from "../../shared/questionDraft";
import { EditorialImage } from "../../shared/components/EditorialImage";

// Destination of "Explore pathway": the original screens 03/08/10/07/09 (M10).
const PATHWAYS: Array<{ key: Pathway; title: string; blurb: string; to?: string; unavailable?: string }> = [
  { key: "remote_sensing", title: "Remote sensing", blurb: "Surface patterns, water extent, indicators", to: "/explore/place" },
  { key: "field_measurement", title: "Field measurements", blurb: "pH, dissolved oxygen, nutrients, microbial tests", to: "/perspectives/research-studio" },
  { key: "ecological", title: "Ecological knowledge", blurb: "Species, habitat, ecosystem health", to: "/perspectives/living-systems" },
  { key: "situated", title: "Situated knowledge", blurb: "Local experiences, changes, use and history", to: "/perspectives/field-notebook" },
  { key: "creative", title: "Creative inquiry", blurb: "Alternative ways of seeing, sensing and representing", to: "/perspectives/beyond-the-visible" },
];
const BADGE: Record<string, { text: string; color: string }> = {
  connected: { text: "Connected source", color: "#2F7D4F" }, not_connected: { text: "Not connected", color: C.warn },
  needs_fieldwork: { text: "Needs fieldwork", color: C.warn }, participation: { text: "Open to contribution", color: "#6A5A9C" },
};
const AV_ORDER = ["connected", "not_connected", "needs_fieldwork", "participation"];

function badgeFor(methods: MethodEntry[]) {
  if (methods.length === 0) return { text: "None known", color: C.muted };
  const best = AV_ORDER.find((a) => methods.some((m) => m.availability === a))!;
  return BADGE[best];
}

function Method({ m }: { m: MethodEntry }) {
  const measured = m.kind === "measurement" || m.kind === "ecological_survey";
  const b = BADGE[m.availability];
  return (
    <li style={{ marginBottom: 8, fontSize: 12, color: C.body }}>
      <strong style={{ color: C.ink }}>{m.label}</strong> <span style={{ color: b.color, fontSize: 10 }}>{b.text}</span>
      <div>{m.mechanism}</div>
      <div style={{ color: C.muted }}>Spatial: {m.spatial_support}. Time: {m.temporal_support}.</div>
      {m.rationale?.map((r) => <div key={r.signal} style={{ color: C.ink }}>Why here ({r.basis === "computed" ? "from an assessment" : "you stated this need"}): {r.text}</div>)}
      {m.preconditions.length > 0 && <div>Needs: {m.preconditions.join("; ")}</div>}
      {measured && m.limitations.length > 0 && <div>Limits: {m.limitations.join("; ")}</div>}
      {measured && m.unsupported_inference.length > 0 && <div>Cannot support: {m.unsupported_inference.join("; ")}</div>}
    </li>
  );
}

export function WaysOfKnowingPage() {
  const ctx = useScreenContext();
  const draft = useQuestionDraft();
  const [sp, setSp] = useSearchParams();
  const raw = sp.get("property");  // untrusted deep link: shape-checked here, validated by the server
  const urlProp = raw && /^[a-z_]{1,60}$/.test(raw) ? raw : null;
  const saved = ctx.latestQuestion?.requirements?.observable_property ?? null;
  const property = urlProp ?? draft.property ?? saved;
  const questionText = ctx.latestQuestion?.text ?? (draft.text.trim() || null);
  const { data, isLoading, error } = useQuery({
    queryKey: ["ways-of-knowing", ctx.investigationId ?? "public", property],
    queryFn: () => (ctx.investigationId ? questionsApi.waysOfKnowing(ctx.investigationId, property) : questionsApi.publicWaysOfKnowing(property)),
  });
  const [open, setOpen] = useState<Pathway | null>(null);
  const ticked = usePlaceSelection();
  const aoi = useMemo(() => ctx.investigationId ? (ctx.aoiGeojson ? JSON.parse(ctx.aoiGeojson) as { type: string; coordinates: unknown } : null)
    : ctx.selection ? areaPolygon({ bbox: ctx.selection.bbox, ring: ctx.selection.ring }) : null, [ctx.investigationId, ctx.aoiGeojson, ctx.selection]);
  const chosen = ctx.investigationId ? scenesForArea(ticked, ctx.aoiGeojson) : ctx.selection?.compare;
  const lab = screenPath("question-lab", ctx.investigationId);
  const missing = ctx.latestQuestion?.requirements?.missing_evidence ?? draft.missing;

  return (
    <ScreenShell back={ctx.back} title="Many Ways of Knowing" subtitle="How else can we understand this place?"
      place={ctx.label ? { label: ctx.label } : undefined}>
      <p style={{ maxWidth: 560, fontSize: 13, color: C.body, margin: "0 0 12px" }}>
        Explore complementary sources of evidence, from measurements to lived experience, to build a richer understanding. A method below is a
        possibility, never data that exists for this place.
      </p>

      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", alignItems: "start" }}>
        <section aria-labelledby="wk-q" style={{ ...card, gridColumn: "1 / -1" }}>
          <div style={{ fontSize: 11, color: C.muted, textTransform: "uppercase", letterSpacing: "0.1em" }} id="wk-q">Your question</div>
          {questionText
            ? <p style={{ margin: "4px 0", fontFamily: serif, fontSize: 22, color: C.ink }}>{questionText}</p>
            : <p style={{ margin: "4px 0", fontSize: 14, color: C.body }}>No question yet. That is fine: you can explore without one, or <Link to={lab} style={{ color: C.warn }}>ask one in the Question Lab</Link>.</p>}
          <fieldset style={{ border: 0, padding: 0, margin: "8px 0 0" }}>
            <legend style={{ fontSize: 12, color: C.body }}>What does your question concern? (optional, skip freely)</legend>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 4 }}>
              {data && Object.entries(data.properties).map(([k, label]) => (
                <button key={k} type="button" aria-pressed={property === k}
                  onClick={() => setSp(property === k ? {} : { property: k }, { replace: true })}
                  style={{ padding: "5px 12px", borderRadius: 999, border: `1px solid ${C.line}`, cursor: "pointer", fontFamily: "inherit", fontSize: 12,
                    background: property === k ? C.ink : "transparent", color: property === k ? C.paper : C.ink }}>{label}</button>
              ))}
            </div>
          </fieldset>
          <div style={{ marginTop: 10, display: "flex", gap: 12, flexWrap: "wrap", fontSize: 13 }}>
            <Link to={lab} style={{ color: C.warn }}>{questionText ? "Refine question" : "Ask a question"} →</Link>
            <Link to={screenPath("blind-spots", ctx.investigationId)} style={{ color: C.warn }}>Inspect the blind spots →</Link>
          </div>
        </section>
      </div>

      {isLoading && <Spinner label="Reading the capability registry…" />}
      {error && <ErrorMessage error={error} />}
      {data && (
        <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start", marginTop: 14 }}>
          <div style={{ gridColumn: "span 2", display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))" }}>
            {PATHWAYS.map((p) => {
              const methods = data.all_methods.filter((m) => m.pathway === p.key);
              const b = badgeFor(methods);
              const expanded = open === p.key;
              return (
                <section key={p.key} aria-label={p.title} style={{ ...card, padding: 0, overflow: "hidden" }}>
                  <EditorialImage id={`pathway-${p.key.replaceAll("_", "-")}`} sizes="(max-width: 760px) 90vw, 240px" style={{ aspectRatio: "3 / 2" }} />
                  <div style={{ padding: 14 }}>
                  <h2 style={{ margin: 0, fontFamily: serif, fontSize: 17, color: C.ink }}>{p.title}</h2>
                  <p style={{ margin: "4px 0 8px", fontSize: 12, color: C.body }}>{p.blurb}</p>
                  <span style={{ fontSize: 11, color: b.color, border: `1px solid ${b.color}`, borderRadius: 999, padding: "1px 8px" }}>{b.text}</span>
                  <div style={{ marginTop: 8 }}>
                    <button type="button" aria-expanded={expanded} onClick={() => setOpen(expanded ? null : p.key)}
                      style={{ all: "unset", cursor: "pointer", color: C.warn, fontSize: 12 }}>
                      {expanded ? "Hide methods" : `Methods (${methods.length})`}
                    </button>
                    {expanded && (methods.length ? <ul style={{ margin: "8px 0 0", padding: 0, listStyle: "none" }}>{methods.map((m) => <Method key={m.id} m={m} />)}</ul>
                      : <p style={{ fontSize: 12 }}>No registered method of this kind is known for {property ? data.properties[property] : "this question"}. Unresolved, not impossible.</p>)}
                  </div>
                  <div style={{ marginTop: 8, fontSize: 12 }}>
                    {p.to ? <Link to={p.to} style={{ color: C.warn }}>Explore pathway →</Link>
                      : <span role="note" style={{ color: C.muted }}>Not yet available: {p.unavailable}.</span>}
                  </div>
                  </div>
                </section>
              );
            })}
          </div>

          <section aria-labelledby="wk-sig" style={card}>
            <h2 id="wk-sig" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 19, color: C.ink }}>What shaped these suggestions</h2>
            <p role="status" style={{ margin: "0 0 8px", fontSize: 12, color: C.body }}>
              {data.grounding === "investigation"
                ? "Grounded in assessments of your saved area, where they exist."
                : "General suggestions for this kind of question. Nothing about your area was assessed, so no assessment shaped them."}
            </p>
            <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 6, fontSize: 12, color: C.body }}>
              {data.signals.map((x) => (
                <li key={x.id}><strong style={{ color: C.ink }}>{x.state === "present" ? "Present" : x.state === "absent" ? "Not found in the assessed scene" : "Unknown"}</strong>{" "}
                  <span style={{ color: C.muted }}>({x.basis === "computed" ? "computed" : x.basis === "user_stated" ? "you stated" : "not assessed"})</span> · {x.label}. {x.detail}</li>
              ))}
            </ul>
            <p style={{ fontSize: 10, color: C.muted, margin: "6px 0 0" }}>Rules {data.signal_policy.id} ({data.signal_policy.status}). {data.signal_policy.note}</p>
            {!property && data.suggested_properties.length > 0 && (
              <p style={{ fontSize: 12 }}>You named {data.suggested_properties.map((k) => data.properties[k]).join(", ")} as missing evidence. Choose it above if your question concerns it; it is not applied for you.</p>
            )}
          </section>

          <section aria-labelledby="wk-un" style={card}>
            <h2 id="wk-un" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 19, color: C.ink }}>What remains unanswered?</h2>
            <ul style={{ margin: 0, paddingLeft: 16, fontSize: 13, color: C.body }}>
              {data.unresolved.map((u) => <li key={u}>{u}</li>)}
              {missing.map((m) => <li key={m}>Missing evidence you named: {m}</li>)}
              {data.unresolved.length === 0 && missing.length === 0 && <li>Nothing flagged. That does not mean the question is answerable.</li>}
            </ul>
            <Unanswered aoi={aoi} chosen={chosen} />
            <p style={{ fontSize: 11, color: C.muted }}>
              {ctx.investigationId ? `${data.inputs.evidence_count} registered evidence item(s); ${data.inputs.spatial_missingness_assessments ?? 0} missing-map assessment(s). ` : "No saved area: existing evidence is not consulted. "}
              Recommendations use: {data.inputs.used.join(", ").replaceAll("_", " ")}. Not used: {data.inputs.not_used.join(", ").replaceAll("_", " ")}.
            </p>
            <Link to="/perspectives"
              style={{ ...darkCard, display: "inline-block", padding: "9px 16px", borderRadius: 10, textDecoration: "none", fontSize: 13 }}>
              Contribute a perspective →
            </Link>
          </section>
        </div>
      )}
      {data && <p style={{ fontSize: 11, color: C.muted, marginTop: 12 }}>Capability registry {data.registry.version} ({data.registry.validation_status}). {data.registry.validation_note}</p>}
    </ScreenShell>
  );
}
