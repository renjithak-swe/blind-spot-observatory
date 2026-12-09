// Screen 13 Collective Perspectives / Knowledge Constellation (13-collective.jpg). Nodes are contributions the
// viewer may see; lines exist only where a person stated the relationship (nothing is inferred or scored).
// Knowledge type (what it is) and review status (how it is assessed) are separate. Spatial View is not built.
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../shared/api/client";
import { ScreenShell, card, serif } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { useSession } from "../../shared/api/useSession";
import { C } from "../explore/pages/PlaceObservatoryPage";

interface Node { id: string; kind: "contribution" | "evidence"; knowledge_type: string; epistemic_class: string | null; review_state: string | null; status: string | null; snippet: string; in_discussion: boolean }
interface Edge { id: string; source: string; target: string; relation_type: string; rationale: string; explicit: boolean }
interface Graph { nodes: Node[]; edges: Edge[]; disagreements: Array<{ id: string; disagreement_type: string; status: string; interpretation: string }>; note: string }

const KT: Record<string, [string, string, string]> = {
  REMOTE_SENSING_EVIDENCE: ["Satellite evidence", "#4F7A5A", "Remote-sensing evidence (e.g. satellite, aerial)"],
  SCIENTIFIC_INTERPRETATION: ["Scientific interpretation", "#4F7FA0", "Analysis, method, model"],
  ECOLOGICAL_INQUIRY: ["Ecological inquiry", "#7A8F3C", "Species, habitat, field study"],
  CREATIVE_INQUIRY: ["Creative inquiry", "#B26A7C", "Art, sound, narrative"],
  SITUATED_KNOWLEDGE: ["Situated knowledge", "#C9922F", "Lived experience, local history"],
};
const REL: Record<string, string> = { SUPPORTS: "Supports", CHALLENGES: "Challenges", CONTEXTUALIZES: "Contextualizes", EXTENDS: "Extends", RAISES_QUESTION: "Raises question", DESCRIBES: "Describes", SUPPLEMENTS: "Supplements" };
// Review status in plain words; "unreviewed" is a visible state, not a lesser one.
const reviewWord = (n: Node) => n.kind === "evidence" ? "Source evidence" : n.status === "NEEDS_REVISION" ? "Needs clarification" : n.review_state === "REVIEWED" ? "Reviewed" : n.review_state === "DISPUTED" ? "Disputed" : n.status === "UNDER_REVIEW" ? "Under review" : n.in_discussion ? "In discussion" : "Unreviewed (visible, not yet assessed)";
const J = { "Content-Type": "application/json" };

function Graph({ g, pick }: { g: Graph; pick: (id: string) => void }) {
  const R = 150, cx = 230, cy = 190;
  const pos = new Map(g.nodes.map((n, i) => [n.id, [cx + R * Math.cos((2 * Math.PI * i) / Math.max(g.nodes.length, 1) - Math.PI / 2), cy + R * Math.sin((2 * Math.PI * i) / Math.max(g.nodes.length, 1) - Math.PI / 2)]]));
  return <svg viewBox="0 0 460 380" role="img" aria-label="Knowledge constellation: contributions around the investigation question, with lines only for stated relationships" style={{ width: "100%", maxHeight: 420 }}>
    <circle cx={cx} cy={cy} r={52} fill={C.ink} /><text x={cx} y={cy - 2} textAnchor="middle" fill={C.paper} fontSize={11} fontFamily={serif}>Open</text><text x={cx} y={cy + 12} textAnchor="middle" fill={C.paper} fontSize={11} fontFamily={serif}>investigation</text>
    {g.edges.map((e) => { const a = pos.get(e.source), b = pos.get(e.target); if (!a || !b) return null;
      return <g key={e.id}><line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#7A9E82" strokeWidth={1.6} strokeDasharray={e.relation_type === "CHALLENGES" ? "5 3" : undefined} /><text x={a[0] + (b[0] - a[0]) * 0.3} y={a[1] + (b[1] - a[1]) * 0.3} fontSize={9} textAnchor="middle" fill={C.ink} style={{ paintOrder: "stroke", stroke: C.paper, strokeWidth: 3 }}>{REL[e.relation_type] ?? e.relation_type}</text></g>; })}
    {g.nodes.map((n) => { const [x, y] = pos.get(n.id)!; const [name, col] = KT[n.knowledge_type] ?? ["Contribution", "#888", ""];
      return <g key={n.id} tabIndex={0} role="button" aria-label={`${name}: ${n.snippet}. ${reviewWord(n)}`} onClick={() => pick(n.id)} onKeyDown={(ev) => { if (ev.key === "Enter" || ev.key === " ") pick(n.id); }} style={{ cursor: "pointer" }}>
        <circle cx={x} cy={y} r={26} fill={col} stroke={n.review_state === "REVIEWED" ? C.ink : "#fff"} strokeWidth={n.review_state === "REVIEWED" ? 3 : 1} strokeDasharray={n.review_state === "NOT_REVIEWED" ? "3 2" : undefined} />
        <text x={x} y={y + 3} textAnchor="middle" fontSize={8} fill="#fff">{name.split(" ")[0]}</text></g>; })}
  </svg>;
}

export function ConstellationPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const signedIn = useSession()?.authenticated === true;
  const q = useQuery({ queryKey: ["constellation", id], queryFn: () => apiFetch<Graph>(`/api/v1/investigations/${id}/constellation`) });
  const [view, setView] = useState<"constellation" | "spatial" | "threads">("constellation");
  const [filter, setFilter] = useState<string>("ALL");
  const [sel, setSel] = useState<string | null>(null);
  const [form, setForm] = useState({ from: "", to: "", type: "SUPPORTS", why: "" });
  const add = useMutation({ mutationFn: () => apiFetch(`/api/v1/contributions/${form.from}/relations`, { method: "POST", headers: J, body: JSON.stringify({ to_contribution_id: form.to, relation_type: form.type, rationale: form.why.trim() }) }),
    onSuccess: () => { setForm({ ...form, why: "" }); void qc.invalidateQueries({ queryKey: ["constellation", id] }); } });
  const g = q.data;
  const contribs = g?.nodes.filter((n) => n.kind === "contribution") ?? [];
  const relTypes = [...new Set((g?.edges ?? []).map((e) => e.relation_type))];
  const shown = contribs.filter((n) => filter === "ALL" || g!.edges.some((e) => e.relation_type === filter && (e.source === n.id || e.target === n.id)));
  const tab = (k: typeof view, label: string) => <button key={k} type="button" role="tab" aria-selected={view === k} onClick={() => setView(k)} style={{ flex: 1, padding: "10px 14px", border: "none", borderRadius: 10, background: view === k ? C.ink : "transparent", color: view === k ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit", fontSize: 14 }}>{label}</button>;
  return (
    <ScreenShell back={{ to: `/investigations/${id}`, label: "Back to investigation" }} kicker="Collective perspectives" title="How is the place changing?" subtitle="A shared investigation bringing together different forms of knowledge." railPath="/investigations">
      {q.isLoading ? <Spinner label="Loading perspectives…" /> : q.error ? <ErrorMessage error={q.error} /> : g && (
        <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
          <div style={{ gridColumn: "span 2", display: "grid", gap: 14, minWidth: 0 }}>
            <div role="tablist" aria-label="Views" style={{ ...card, padding: 6, display: "flex", gap: 6 }}>{tab("constellation", "Knowledge Constellation")}{tab("spatial", "Spatial View")}{tab("threads", "Evidence Threads")}</div>
            {view === "constellation" && <section style={card} aria-label="Knowledge constellation">
              {g.nodes.length === 0 ? <p style={{ fontSize: 13 }}>No contributions are visible here yet. Contributions appear after they are submitted with consent that lets this audience see them.</p> : <Graph g={g} pick={setSel} />}
              {g.edges.length === 0 && g.nodes.length > 0 && <p role="note" style={{ fontSize: 12, color: C.muted }}>No relationships have been stated yet, so there are no lines. Contributors can state one below.</p>}
              {sel && (() => { const n = g.nodes.find((x) => x.id === sel); return n ? <p style={{ fontSize: 13 }}><strong>{KT[n.knowledge_type]?.[0]}</strong>: {n.snippet} <em>({reviewWord(n)})</em></p> : null; })()}
            </section>}
            {view === "spatial" && <section style={card}><p role="note" style={{ fontSize: 13 }}>Not yet available. Contribution locations are shared only at the precision each contributor chose, and no map of them is built yet.</p></section>}
            {view === "threads" && <section style={card} aria-label="Evidence threads"><h3 style={{ margin: "0 0 6px", fontFamily: serif, color: C.ink }}>Evidence threads</h3>
              {g.edges.length === 0 ? <p style={{ fontSize: 13 }}>No threads yet: nothing links these contributions to each other or to evidence.</p> : <ul style={{ paddingLeft: 18, fontSize: 13 }}>{g.edges.map((e) => { const a = g.nodes.find((n) => n.id === e.source), b = g.nodes.find((n) => n.id === e.target); return <li key={e.id}><strong>{a?.snippet}</strong> {REL[e.relation_type] ?? e.relation_type} <strong>{b?.snippet}</strong>{e.rationale ? ` — ${e.rationale}` : ""}</li>; })}</ul>}</section>}
            <section style={card} aria-labelledby="rc"><h3 id="rc" style={{ margin: "0 0 6px", fontFamily: serif, fontSize: 20, color: C.ink }}>Related contributions ({contribs.length})</h3>
              <div role="group" aria-label="Filter by relationship" style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 8 }}>
                {["ALL", ...relTypes].map((t) => <button key={t} type="button" aria-pressed={filter === t} onClick={() => setFilter(t)} style={{ padding: "4px 12px", borderRadius: 999, border: `1px solid ${C.line}`, background: filter === t ? C.ink : "transparent", color: filter === t ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit", fontSize: 12 }}>{t === "ALL" ? `All (${contribs.length})` : REL[t] ?? t}</button>)}</div>
              <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 8, gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))" }}>
                {shown.map((n) => <li key={n.id} style={{ border: `1px solid ${C.line}`, borderRadius: 10, padding: 8, fontSize: 12 }}><span style={{ color: KT[n.knowledge_type]?.[1], fontWeight: 700 }}>{KT[n.knowledge_type]?.[0]}</span><div style={{ fontSize: 13 }}>{n.snippet || "(no text)"}</div><div style={{ color: C.muted }}>{reviewWord(n)}</div></li>)}</ul></section>
            {signedIn && contribs.length > 1 && <section style={card} aria-labelledby="sr"><h3 id="sr" style={{ margin: "0 0 6px", fontFamily: serif, fontSize: 18, color: C.ink }}>State a relationship</h3>
              <form onSubmit={(e) => { e.preventDefault(); add.mutate(); }} style={{ display: "grid", gap: 6, maxWidth: 520 }}>
                <label style={{ fontSize: 12 }}>Your contribution<select value={form.from} onChange={(e) => setForm({ ...form, from: e.target.value })} style={{ display: "block", width: "100%", padding: 6 }}><option value="">Choose…</option>{contribs.map((n) => <option key={n.id} value={n.id}>{n.snippet.slice(0, 60) || n.id}</option>)}</select></label>
                <label style={{ fontSize: 12 }}>Relationship<select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} style={{ display: "block", width: "100%", padding: 6 }}>{["SUPPORTS", "CHALLENGES", "CONTEXTUALIZES", "EXTENDS", "RAISES_QUESTION"].map((t) => <option key={t} value={t}>{REL[t]}</option>)}</select></label>
                <label style={{ fontSize: 12 }}>To<select value={form.to} onChange={(e) => setForm({ ...form, to: e.target.value })} style={{ display: "block", width: "100%", padding: 6 }}><option value="">Choose…</option>{contribs.filter((n) => n.id !== form.from).map((n) => <option key={n.id} value={n.id}>{n.snippet.slice(0, 60) || n.id}</option>)}</select></label>
                <label style={{ fontSize: 12 }}>Why do you see this relationship?<input value={form.why} maxLength={1000} onChange={(e) => setForm({ ...form, why: e.target.value })} style={{ display: "block", width: "100%", boxSizing: "border-box", padding: 6 }} /></label>
                <button type="submit" disabled={!form.from || !form.to || !form.why.trim() || add.isPending} style={{ padding: "7px 14px", borderRadius: 8, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", width: "fit-content" }}>Add relationship</button>
                <span style={{ fontSize: 11, color: C.muted }}>Only the author of the first contribution can state it; it is their statement, not a finding.</span>
                {add.error && <ErrorMessage error={add.error} />}</form></section>}
          </div>
          <aside style={{ display: "grid", gap: 14, minWidth: 0 }}>
            <section style={card}><h3 style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>How to read this constellation</h3><p style={{ fontSize: 13, margin: 0 }}>Each node is a contribution from a different way of knowing. Lines show relationships between them. <strong style={{ background: "#EAF1C8" }}>{g.note}</strong> Colour is what it is; the outline shows review: solid dark = reviewed, dashed = not yet reviewed.</p></section>
            <section style={card} aria-labelledby="dg"><h3 id="dg" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 18, color: C.ink }}>Current disagreements</h3>
              {g.disagreements.length === 0 ? <p style={{ fontSize: 13, margin: 0 }}>No disagreement has been recorded in this investigation.</p> : <ul style={{ paddingLeft: 18, fontSize: 13, margin: 0 }}>{g.disagreements.map((d) => <li key={d.id}>{d.disagreement_type.replaceAll("_", " ").toLowerCase()}: {d.status.replaceAll("_", " ").toLowerCase()}{d.interpretation ? ` — ${d.interpretation}` : ""}</li>)}</ul>}</section>
            <section style={card} aria-label="Legend"><h3 style={{ margin: "0 0 4px", fontSize: 15, color: C.ink }}>Knowledge type (what it is)</h3>
              <ul style={{ listStyle: "none", margin: 0, padding: 0, fontSize: 12, display: "grid", gap: 3 }}>{Object.entries(KT).map(([k, [n, col, d]]) => <li key={k}><span aria-hidden="true" style={{ color: col }}>●</span> <strong>{n}</strong> <span style={{ color: C.muted }}>{d}</span></li>)}</ul>
              <h3 style={{ margin: "10px 0 4px", fontSize: 15, color: C.ink }}>Review status (how it is assessed)</h3>
              <p style={{ fontSize: 12, margin: 0 }}>Reviewed · In discussion · Under review · Needs clarification · Unreviewed (visible, not yet assessed)</p></section>
            <Link to="/review" style={{ color: C.warn, fontSize: 13 }}>Review &amp; governance →</Link>
          </aside>
        </div>)}
    </ScreenShell>
  );
}
