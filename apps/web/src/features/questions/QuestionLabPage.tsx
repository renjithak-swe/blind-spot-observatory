// Screen 11 Question Lab (11-explorer.jpg; prototype view 11), G18 restoration: its own screen, not part of 05.
// "You don't need to have an answer to ask an important question." Open-ended wording first; every
// structured field is optional (no observable property is required). Saved as a new question version only
// when the person presses Save (no autosave: the mock's "Autosaved" is replaced by an explicit save until
// M08 drafts, D-B-2). Optional AI help is deferred to M15; Perspectives (06-10) arrive in M10.
import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { questionsApi, type Requirements } from "./api";
import { useScreenContext } from "../../shared/hooks/useScreenContext";
import { ScreenShell, card, darkCard, serif } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { C, SaveArea } from "../explore/pages/PlaceObservatoryPage";
import { screenPath } from "../../shared/navigation";
import { useQuestionDraft, setQuestionDraft, clearQuestionDraft } from "../../shared/questionDraft";
import { investigationsApi } from "../investigations/api";
import { EditorialImage } from "../../shared/components/EditorialImage";
import { useSession } from "../../shared/api/useSession";

const MAX = 2000;
const GENERAL_UNKNOWNS = [
  { t: "Temporal gaps", d: "Changes between observation dates are not visible." },
  { t: "Measurement limits", d: "Small or fine-grained changes may not be captured at the nominal resolution." },
  { t: "Not measured", d: "Water quality or ecological health cannot be established from optical imagery alone." },
];
const MISSING_CHIPS = ["Water quality", "Biodiversity", "Underwater conditions", "Higher-resolution imagery", "Longer time series"];
const PERSPECTIVES: Array<[string, string]> = [["Citizen / Community", "/perspectives/field-notebook"], ["Scientist", "/perspectives/research-studio"], ["Artist", "/perspectives/beyond-the-visible"], ["Ecologist", "/perspectives/living-systems"], ["Other perspective", "/perspectives"]];

export function QuestionLabPage() {
  const ctx = useScreenContext();
  const qc = useQueryClient();
  const draft = useQuestionDraft();
  const signedIn = useSession()?.authenticated === true;
  const [custom, setCustom] = useState("");
  const wow = useQuery({ queryKey: ["ways-of-knowing", ctx.investigationId ?? "public", null], queryFn: () => ctx.investigationId ? questionsApi.waysOfKnowing(ctx.investigationId, null) : questionsApi.publicWaysOfKnowing(null) });
  const evidence = useQuery({ queryKey: ["investigation-evidence", ctx.investigationId], queryFn: () => investigationsApi.evidence(ctx.investigationId!), enabled: !!ctx.investigationId });
  const save = useMutation({
    mutationFn: () => {
      const r: Requirements = { place: draft.place.trim() || null, time: draft.time.trim() || null, scale: draft.scale.trim() || null,
        observable_property: draft.property, missing_evidence: draft.missing };
      return questionsApi.addVersion(ctx.investigationId!, draft.text.trim(), r);
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["investigation-questions", ctx.investigationId] }); clearQuestionDraft(); },
  });
  const toggle = (m: string) => setQuestionDraft({ missing: draft.missing.includes(m) ? draft.missing.filter((x) => x !== m) : [...draft.missing, m].slice(0, 10) });
  const text = draft.text;
  const field = { display: "block", width: "100%", boxSizing: "border-box", marginTop: 2, padding: "6px 8px", fontSize: 13, border: `1px solid ${C.line}`, borderRadius: 8, background: "#fff", fontFamily: "inherit" } as const;

  return (
    <ScreenShell back={{ to: screenPath("ways-of-knowing", ctx.investigationId), label: "Back to Many Ways of Knowing" }}
      kicker="The Question Lab" title="What makes you curious?" subtitle="You don’t need to have an answer to ask an important question."
      place={ctx.label ? { label: ctx.label } : undefined}>
      <EditorialImage id="question-lab-banner" sizes="(max-width: 760px) 100vw, 1100px" style={{ borderRadius: 14, aspectRatio: "5 / 1", marginBottom: 14 }} />
      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <div style={{ gridColumn: "span 2", display: "grid", gap: 14, minWidth: 0 }}>
          <section aria-labelledby="ql-q" style={card}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
              <h2 id="ql-q" style={{ margin: 0, fontFamily: serif, fontSize: 21, color: C.ink }}>Your question</h2>
              <span role="status" style={{ fontSize: 11, color: C.muted }}>{text ? "Draft · not saved yet" : "Nothing written yet"}</span>
            </div>
            {ctx.latestQuestion && <p style={{ fontSize: 12, color: C.body, margin: "6px 0 0" }}>Saved question: “{ctx.latestQuestion.text}”. Saving adds a new version; earlier wording is kept.</p>}
            <label style={{ display: "block", marginTop: 8, fontSize: 12, color: C.body }}>Write it in your own words
              <textarea value={text} maxLength={MAX} rows={3} onChange={(e) => setQuestionDraft({ text: e.target.value })}
                placeholder="Why does the lake appear different in different satellite images?"
                style={{ ...field, fontFamily: serif, fontSize: 18, resize: "vertical" }} />
            </label>
            <div style={{ textAlign: "right", fontSize: 11, color: C.muted }}>{text.length} / {MAX}</div>
            <details style={{ marginTop: 6 }}>
              <summary style={{ cursor: "pointer", fontSize: 12, color: C.warn }}>Add optional details (none are required)</summary>
              <label style={{ display: "block", fontSize: 12, marginTop: 6 }}>What does it concern?
                <select value={draft.property ?? ""} onChange={(e) => setQuestionDraft({ property: e.target.value || null })} style={field}>
                  <option value="">Not chosen</option>
                  {wow.data && Object.entries(wow.data.properties).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label style={{ display: "block", fontSize: 12, marginTop: 6 }}>Place<input style={field} maxLength={200} value={draft.place} onChange={(e) => setQuestionDraft({ place: e.target.value })} /></label>
              <label style={{ display: "block", fontSize: 12, marginTop: 6 }}>Time<input style={field} maxLength={200} value={draft.time} onChange={(e) => setQuestionDraft({ time: e.target.value })} /></label>
              <label style={{ display: "block", fontSize: 12, marginTop: 6 }}>Scale<input style={field} maxLength={120} value={draft.scale} onChange={(e) => setQuestionDraft({ scale: e.target.value })} /></label>
            </details>
          </section>

          <section aria-labelledby="ql-ev" style={card}>
            <h2 id="ql-ev" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 19, color: C.ink }}>Related evidence to explore</h2>
            <p style={{ margin: "0 0 8px", fontSize: 12, color: C.body }}>Existing observations and context that might help you investigate this question.</p>
            {ctx.investigationId
              ? (evidence.data?.length
                ? <ul style={{ margin: 0, paddingLeft: 16, fontSize: 13, color: C.body }}>{evidence.data.map((e) => <li key={e.id}>{e.title} ({e.evidence_kind}, {e.epistemic_class})</li>)}</ul>
                : <p style={{ margin: 0, fontSize: 12 }}>Nothing is registered in this investigation yet. That says nothing about what exists elsewhere.</p>)
              : <p style={{ margin: 0, fontSize: 12 }}>No saved area, so no evidence is consulted. Browse what the catalogues hold on the place page.</p>}
            <div style={{ marginTop: 8, fontSize: 13 }}><Link to="/explore/place" style={{ color: C.warn }}>Explore all evidence →</Link></div>
          </section>

          <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))" }}>
            <section aria-labelledby="ql-inv" style={card}>
              <h2 id="ql-inv" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>Invite different perspectives</h2>
              <p style={{ margin: "0 0 8px", fontSize: 12, color: C.body }}>This question can benefit from multiple ways of knowing.</p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {PERSPECTIVES.map(([p, to]) => <Link key={p} to={to} style={{ padding: "6px 10px", borderRadius: 10, border: `1px solid ${C.line}`, background: C.sel, color: C.ink, fontSize: 12, textDecoration: "none" }}>{p}</Link>)}
              </div>
              <p style={{ fontSize: 11, color: C.muted, margin: "6px 0 0" }}>Each opens that pathway so you can contribute that way yourself. Inviting other people to a question is not yet available. A perspective is a way to take part, not a permission.</p>
            </section>
            <section aria-labelledby="ql-miss" style={card}>
              <h2 id="ql-miss" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>Identify missing evidence</h2>
              <p style={{ margin: "0 0 8px", fontSize: 12, color: C.body }}>What information is not yet available or hard to measure?</p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                {[...MISSING_CHIPS, ...draft.missing.filter((m) => !MISSING_CHIPS.includes(m))].map((m) => (
                  <button key={m} type="button" aria-pressed={draft.missing.includes(m)} onClick={() => toggle(m)}
                    style={{ padding: "5px 12px", borderRadius: 999, border: `1px solid ${C.line}`, cursor: "pointer", fontFamily: "inherit", fontSize: 12,
                      background: draft.missing.includes(m) ? C.ink : "transparent", color: draft.missing.includes(m) ? C.paper : C.ink }}>{m}</button>
                ))}
              </div>
              <p style={{ fontSize: 11, color: C.muted, margin: "8px 0 0" }}>
                What you name here shapes the suggestions in <Link to={screenPath("ways-of-knowing", ctx.investigationId)} style={{ color: C.warn }}>Many Ways of Knowing</Link>:
                “Higher-resolution imagery” and “Longer time series” are matched to methods; other items are kept as written and not interpreted.
              </p>
              <form onSubmit={(e) => { e.preventDefault(); const v = custom.trim(); if (v && !draft.missing.includes(v)) toggle(v); setCustom(""); }} style={{ marginTop: 8, display: "flex", gap: 6 }}>
                <input aria-label="Add your own missing evidence" placeholder="+ Add your own" maxLength={200} value={custom} onChange={(e) => setCustom(e.target.value)} style={{ ...field, marginTop: 0 }} />
                <button type="submit" style={{ padding: "6px 12px", borderRadius: 8, border: `1px solid ${C.line}`, background: "transparent", cursor: "pointer", fontFamily: "inherit" }}>Add</button>
              </form>
            </section>
          </div>
        </div>

        <div style={{ display: "grid", gap: 14, minWidth: 0 }}>
          <section aria-labelledby="ql-unk" style={card}>
            <h2 id="ql-unk" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 19, color: C.ink }}>What is still unknown?</h2>
            <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 8, fontSize: 12, color: C.body }}>
              {GENERAL_UNKNOWNS.map((u) => <li key={u.t}><strong style={{ color: C.ink }}>{u.t}</strong> · {u.d}</li>)}
            </ul>
            <p style={{ fontSize: 10, color: C.muted, margin: "6px 0 0" }}>General limits of satellite observation, not findings about this place.</p>
          </section>
          <section aria-labelledby="ql-more" style={card}>
            <h2 id="ql-more" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 19, color: C.ink }}>Ways to explore further</h2>
            <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 6, fontSize: 13 }}>
              <li><Link to="/explore/place" style={{ color: C.warn }}>Compare with a different time period →</Link></li>
              <li><Link to={screenPath("ways-of-knowing", ctx.investigationId)} style={{ color: C.warn }}>Look for ground measurements or field studies →</Link></li>
              <li><Link to={screenPath("ways-of-knowing", ctx.investigationId)} style={{ color: C.warn }}>Explore ecological and community knowledge →</Link></li>
              <li><Link to={screenPath("blind-spots", ctx.investigationId)} style={{ color: C.warn }}>See what the observations cannot show →</Link></li>
            </ul>
            <p style={{ fontSize: 10, color: C.muted, margin: "6px 0 0" }}>Suggested sub-questions (AI) are not offered: optional AI help is deferred to M15.</p>
          </section>
          <section aria-labelledby="ql-keep" style={{ ...darkCard, borderRadius: 14 }}>
            <h2 id="ql-keep" style={{ margin: "0 0 6px", fontFamily: serif, fontSize: 19 }}>Preserve as an open question</h2>
            {ctx.investigationId && signedIn ? (
              <>
                <p style={{ fontSize: 12, margin: "0 0 8px" }}>Adds this wording, with the optional details, as a new version of the investigation’s question.</p>
                <button type="button" disabled={!text.trim() || save.isPending} onClick={() => save.mutate()}
                  style={{ padding: "9px 16px", borderRadius: 10, border: "none", cursor: text.trim() ? "pointer" : "not-allowed", background: C.paper, color: C.ink, fontFamily: "inherit" }}>
                  {save.isPending ? "Saving…" : "Save question →"}
                </button>
                {save.isSuccess && <p role="status" style={{ fontSize: 12 }}>Saved as version {save.data.version_number}. <Link to={screenPath("ways-of-knowing", ctx.investigationId)} style={{ color: C.paper }}>See ways of knowing →</Link></p>}
                {save.error && <ErrorMessage error={save.error} />}
              </>
            ) : (
              <div style={{ fontSize: 12 }}>
                <p style={{ margin: "0 0 8px" }}>{ctx.investigationId ? "Sign in as the owner or an editor to save." : "A question is kept with a saved area. Your wording stays here until you leave; nothing is saved without your action."}</p>
                {!ctx.investigationId && ctx.selection && <div style={{ background: C.paper, color: C.ink, padding: 10, borderRadius: 10 }}><SaveArea area={{ bbox: ctx.selection.bbox, ring: ctx.selection.ring }} label={ctx.selection.label} region={ctx.selection.region} isLoggedIn={signedIn} /></div>}
              </div>
            )}
          </section>
        </div>
      </div>
    </ScreenShell>
  );
}
