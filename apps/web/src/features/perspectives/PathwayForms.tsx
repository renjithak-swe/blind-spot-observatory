// Pathway-specific fields (pathway screens). Controlled: the page owns the content object and saves it explicitly.
import type { ReactNode } from "react";
import { C } from "../explore/pages/PlaceObservatoryPage";
import { RESEARCH_KINDS } from "./pathways";

export type Content = Record<string, unknown>;
interface P { c: Content; set: (k: string, v: unknown) => void; locked: boolean }
const s = (c: Content, k: string) => (typeof c[k] === "string" ? (c[k] as string) : "");
const input = { width: "100%", boxSizing: "border-box", padding: 8, border: `1px solid ${C.line}`, borderRadius: 8, fontFamily: "inherit", fontSize: 14, background: "#fff" } as const;

export const Unavailable = ({ children }: { children: ReactNode }) => <span role="note" style={{ fontSize: 11, color: C.muted, border: `1px dashed ${C.line}`, borderRadius: 8, padding: "3px 8px", display: "inline-block" }}>Not yet available: {children}</span>;

function Chips({ legend, value, options, onPick, locked }: { legend: string; value: string; options: Array<[string, string]>; onPick: (v: string) => void; locked: boolean }) {
  return <fieldset style={{ border: 0, padding: 0, margin: "0 0 12px" }}><legend style={{ fontSize: 14, fontWeight: 600, color: C.ink, marginBottom: 6 }}>{legend}</legend>
    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>{options.map(([v, l]) => <label key={v} style={{ border: `1px solid ${value === v ? C.ink : C.line}`, background: value === v ? C.sel : "transparent", borderRadius: 10, padding: "8px 12px", fontSize: 13, cursor: locked ? "default" : "pointer" }}>
      <input type="radio" name={legend} checked={value === v} disabled={locked} onChange={() => onPick(v)} style={{ marginRight: 6 }} />{l}</label>)}</div></fieldset>;
}
const Count = ({ n, max }: { n: number; max: number }) => <div style={{ fontSize: 11, color: C.muted, textAlign: "right" }}>{n} / {max}</div>;

export function FieldNotebookForm({ c, set, locked }: P) {
  return <>
    <Chips legend="What brings you here?" value={s(c, "motive")} locked={locked} onPick={(v) => set("motive", v)} options={[["CHANGED", "Something has changed"], ["UNUSUAL", "I noticed something unusual"], ["MEMORY", "I want to share a memory"], ["MISMATCH", "The observations here don't match my experience"], ["OTHER", "Something else"]]} />
    <label style={{ fontSize: 14, fontWeight: 600, color: C.ink }}>Tell us in your own words.
      <textarea rows={5} maxLength={500} disabled={locked} value={s(c, "account")} onChange={(e) => set("account", e.target.value)} style={{ ...input, marginTop: 6 }} /></label>
    <Count n={s(c, "account").length} max={500} />
    <label style={{ fontSize: 13 }}>When did you notice this? (date or period, optional)
      <input maxLength={100} disabled={locked} value={s(c, "observed_period")} onChange={(e) => set("observed_period", e.target.value)} style={{ ...input, marginTop: 4 }} /></label>
    <div style={{ display: "flex", gap: 8, flexWrap: "wrap", margin: "10px 0" }}><Unavailable>voice notes</Unavailable><Unavailable>marking a place on the map (choose what location is shared with your consent instead)</Unavailable></div>
    <aside aria-label="A few helpful questions" style={{ fontSize: 12, color: C.body }}><strong>A few helpful questions</strong> (to think about, not required): when did you first notice this? Where around the place was it? Have you noticed it repeatedly? Did you observe it yourself?</aside>
  </>;
}

export function ResearchStudioForm({ c, set, locked, created }: P & { created: boolean }) {
  const t = (k: string, label: string, rows: number, max: number, star = false) => <label style={{ display: "block", fontSize: 14, fontWeight: 600, color: C.ink, margin: "10px 0 0" }}>{label}{star && " *"}
    <textarea rows={rows} maxLength={max} disabled={locked} value={s(c, k)} onChange={(e) => set(k, e.target.value)} style={{ ...input, marginTop: 4 }} /></label>;
  return <>
    <Chips legend="What kind of contribution?" value={s(c, "kind")} locked={locked || created} onPick={(v) => set("kind", v)} options={RESEARCH_KINDS.map(([v, l]) => [v, l])} />
    {created && <p style={{ fontSize: 11, color: C.muted, margin: "-6px 0 8px" }}>The kind is fixed once the draft exists; start another to change it.</p>}
    <label style={{ fontSize: 14, fontWeight: 600, color: C.ink }}>Title *<input maxLength={200} disabled={locked} value={s(c, "title")} onChange={(e) => set("title", e.target.value)} style={{ ...input, marginTop: 4 }} /></label>
    {t("account", "Summary", 4, 2000, true)}{t("methodology", "Methodology & rationale", 5, 4000)}{t("implications", "Implications", 3, 2000)}{t("next_steps", "Recommended next steps", 3, 2000)}
    <div style={{ margin: "10px 0" }}><Unavailable>map drawing, pixel inspector and analysis workspace here (they live in the Comparison Studio and Blind Spot Explorer), and notebook or script attachments (photographs only)</Unavailable></div>
  </>;
}

export function BeyondVisibleForm({ c, set, locked }: P) {
  return <>
    <Chips legend="1. Choose a medium of inquiry" value={s(c, "medium")} locked={locked} onPick={(v) => set("medium", v)} options={[["VISUAL", "Visual art & cartography"], ["SOUND", "Sound & listening"], ["PHOTO_FILM", "Photography & film"], ["STORY", "Storytelling & memory"], ["INSTALLATION", "Installation & performance"], ["SENSING", "Experimental sensing"]]} />
    <label style={{ fontSize: 14, fontWeight: 600, color: C.ink }}>2. Artist statement *
      <textarea rows={5} maxLength={500} disabled={locked} value={s(c, "account")} onChange={(e) => set("account", e.target.value)} style={{ ...input, marginTop: 4 }} /></label>
    <Count n={s(c, "account").length} max={500} />
    <div style={{ margin: "8px 0" }}><strong style={{ fontSize: 14, color: C.ink }}>3. Attach your work</strong> <span style={{ fontSize: 12 }}>— photographs and images (JPEG, PNG) are added once the draft is saved.</span><div style={{ marginTop: 4 }}><Unavailable>audio, video, PDFs and large files</Unavailable></div></div>
    <label style={{ display: "block", fontSize: 13, margin: "8px 0" }}><input type="checkbox" disabled={locked} checked={c.rights_confirmed === true} onChange={(e) => set("rights_confirmed", e.target.checked)} /> I am the creator or have the right to share this work. *</label>
    <div style={{ fontSize: 12 }}><Unavailable>public display, remix or reuse under a Creative Commons licence (your consent choices decide who sees it, and reuse is not permitted in this version)</Unavailable></div>
  </>;
}

type Obs = { group: string; taxon: string; state: string; note?: string };
const STATES: Array<[string, string, string]> = [["OBSERVED", "Species observed", "Occurrence recorded"], ["NOT_DETECTED", "Not detected", "Surveyed, but no evidence found: not the same as absent"], ["NOT_SURVEYED", "Not surveyed", "No relevant survey conducted"], ["UNKNOWN", "Unknown", "Insufficient information to determine"]];
export function LivingSystemsForm({ c, set, locked }: P) {
  const obs = (Array.isArray(c.observations) ? c.observations : []) as Obs[];
  const upd = (i: number, patch: Partial<Obs>) => set("observations", obs.map((o, j) => (j === i ? { ...o, ...patch } : o)));
  return <>
    <label style={{ fontSize: 14, fontWeight: 600, color: C.ink }}>Survey area *<input maxLength={200} disabled={locked} value={s(c, "survey_area")} onChange={(e) => set("survey_area", e.target.value)} style={{ ...input, marginTop: 4 }} /></label>
    <div style={{ display: "grid", gap: 8, gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", margin: "10px 0" }}>
      <label style={{ fontSize: 13 }}>Method <select disabled={locked} value={s(c, "method") || ""} onChange={(e) => set("method", e.target.value)} style={input}><option value="">Choose…</option>{[["VISUAL_TRANSECT", "Visual survey (transect)"], ["POINT_COUNT", "Point count"], ["OPPORTUNISTIC", "Opportunistic"], ["OTHER", "Other"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
      <label style={{ fontSize: 13 }}>Duration (minutes)<input type="number" min={0} max={1440} disabled={locked} value={typeof c.duration_minutes === "number" ? c.duration_minutes : ""} onChange={(e) => set("duration_minutes", e.target.value === "" ? undefined : Number(e.target.value))} style={input} /></label>
      <label style={{ fontSize: 13 }}>Observers<input type="number" min={1} max={100} disabled={locked} value={typeof c.observers === "number" ? c.observers : ""} onChange={(e) => set("observers", e.target.value === "" ? undefined : Number(e.target.value))} style={input} /></label></div>
    <label style={{ fontSize: 13 }}>Sampling design (optional)<input maxLength={500} disabled={locked} value={s(c, "design")} onChange={(e) => set("design", e.target.value)} placeholder="e.g. 500 m shoreline transect, morning survey" style={input} /></label>
    <label style={{ display: "block", fontSize: 13, margin: "10px 0" }}><input type="checkbox" disabled={locked} checked={c.protect_sensitive !== false} onChange={(e) => set("protect_sensitive", e.target.checked)} /> Protect sensitive species locations (default on; precise locations are never shown, and the location you share is chosen in your consent)</label>
    <h3 style={{ fontSize: 15, color: C.ink, margin: "12px 0 4px" }}>Species observations & observation states</h3>
    <ul aria-label="Observation states" style={{ display: "grid", gap: 6, gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", listStyle: "none", padding: 0, margin: "0 0 8px", fontSize: 12 }}>{STATES.map(([k, l, d]) => <li key={k} style={{ border: `1px solid ${C.line}`, borderRadius: 8, padding: 6 }}><strong>{l}</strong><div style={{ color: C.muted }}>{d}</div></li>)}</ul>
    {obs.map((o, i) => <div key={i} style={{ display: "grid", gap: 6, gridTemplateColumns: "1fr 1fr 1fr 2fr auto", alignItems: "end", marginBottom: 6 }}>
      <label style={{ fontSize: 11 }}>Group<input aria-label={`Group ${i + 1}`} maxLength={60} disabled={locked} value={o.group} onChange={(e) => upd(i, { group: e.target.value })} style={input} /></label>
      <label style={{ fontSize: 11 }}>Taxon<input aria-label={`Taxon ${i + 1}`} maxLength={100} disabled={locked} value={o.taxon} onChange={(e) => upd(i, { taxon: e.target.value })} style={input} /></label>
      <label style={{ fontSize: 11 }}>State<select aria-label={`State ${i + 1}`} disabled={locked} value={o.state} onChange={(e) => upd(i, { state: e.target.value })} style={input}>{STATES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <label style={{ fontSize: 11 }}>Note<input aria-label={`Note ${i + 1}`} maxLength={300} disabled={locked} value={o.note ?? ""} onChange={(e) => upd(i, { note: e.target.value })} style={input} /></label>
      {!locked && <button type="button" aria-label={`Remove observation ${i + 1}`} onClick={() => set("observations", obs.filter((_, j) => j !== i))}>×</button>}</div>)}
    {!locked && obs.length < 50 && <button type="button" onClick={() => set("observations", [...obs, { group: "", taxon: "", state: "UNKNOWN" }])} style={{ padding: "6px 12px", borderRadius: 8, border: `1px solid ${C.ink}`, background: "transparent", color: C.ink, fontFamily: "inherit" }}>+ Add an observation</button>}
    <div style={{ marginTop: 10 }}><Unavailable>habitat map, ecological relationship diagram and seasonal calendar (illustrative in the original design; no ecological data source is connected)</Unavailable></div>
  </>;
}
