// Screen 12 Alternative Observation Studio (12-proposals.jpg) and its parts: 12A design (/proposals/new),
// 12B workspace (/proposals/:id), 12C browse (the "Explore existing proposals" section of /proposals).
// Joining a proposal is joining a discussion; it gives no right to edit the proposal or the investigation.
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { collabApi, proposalsApi, STATUS_WORDS, THEMES, type BrowseRow } from "./api";
import { investigationsApi } from "../investigations/api";
import { ScreenShell, card, darkCard, serif } from "../../shared/components/ScreenShell";
import { EditorialImage } from "../../shared/components/EditorialImage";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { useSession } from "../../shared/api/useSession";
import { C } from "../explore/pages/PlaceObservatoryPage";

const themeName = (t: string | null) => THEMES.find(([k]) => k === t)?.[1] ?? "Unclassified";
const chip = (t: string) => <span style={{ fontSize: 11, padding: "2px 9px", borderRadius: 999, background: C.sel, border: `1px solid ${C.line}`, color: C.ink }}>{t}</span>;
const Frame = ({ children, back = { to: "/investigations", label: "Back to investigations" } }: { children: React.ReactNode; back?: { to: string; label: string } }) =>
  <ScreenShell back={back} kicker="Alternative observation studio" title="What should we observe differently?" subtitle="Turn a blind spot into a plan for new observations." railPath="/proposals">{children}</ScreenShell>;

function Row({ p }: { p: BrowseRow }) {
  return <li style={{ ...card, listStyle: "none" }}>
    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>{chip(themeName(p.theme))}{chip(STATUS_WORDS[p.status] ?? p.status)}</div>
    <Link to={`/proposals/${p.id}`} style={{ display: "block", fontFamily: serif, fontSize: 19, color: C.ink, margin: "6px 0 2px" }}>{p.question}</Link>
    <div style={{ fontSize: 12, color: C.body }}>{p.collaborators} collaborator{p.collaborators === 1 ? "" : "s"} · {p.discussions} discussion{p.discussions === 1 ? "" : "s"}{p.joined ? " · you have joined" : ""}</div>
    <div style={{ fontSize: 11, color: C.muted }}>in {p.investigation_title}</div></li>;
}

export function ProposalStudioPage() {
  const [theme, setTheme] = useState<string | undefined>();
  const all = useQuery({ queryKey: ["proposal-browse"], queryFn: () => collabApi.browse() });
  const rows = (all.data ?? []).filter((p) => !theme || p.theme === theme);
  const count = (t: string) => (all.data ?? []).filter((p) => p.theme === t).length;
  return <Frame>
    <EditorialImage id="pathway-ecological" sizes="(max-width: 760px) 100vw, 900px" style={{ borderRadius: 14, aspectRatio: "5 / 1", marginBottom: 14 }} />
    <section style={{ ...darkCard, marginBottom: 14 }} aria-label="Connected blind spot"><div style={{ fontSize: 11, letterSpacing: "0.1em" }}>CONNECTED BLIND SPOT</div>
      <p style={{ margin: "4px 0", fontFamily: serif, fontSize: 18 }}>A proposal starts from something current observations do not capture.</p>
      <Link to="/explore/blind-spots" style={{ color: "#E6B877", fontSize: 13 }}>Inspect the blind spots →</Link></section>
    <h2 style={{ fontFamily: serif, fontSize: 24, color: C.ink, margin: "0 0 8px" }}>Choose your next step</h2>
    <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
      <section style={card} aria-labelledby="np"><div style={{ fontSize: 11, color: C.body }}>START A NEW PROPOSAL</div><h3 id="np" style={{ margin: "2px 0", fontFamily: serif, fontSize: 22, color: C.ink }}>Propose a new way to observe</h3>
        <ul style={{ fontSize: 13, paddingLeft: 18 }}><li>Define a research question</li><li>Design an observation approach</li><li>Ask for collaborators and feedback in the discussion</li></ul>
        <Link to="/proposals/new" style={{ display: "inline-block", padding: "8px 16px", borderRadius: 10, background: C.ink, color: C.paper, textDecoration: "none" }}>Start a new proposal →</Link></section>
      <section style={card} aria-labelledby="jp"><div style={{ fontSize: 11, color: C.body }}>JOIN AN EXISTING PROPOSAL</div><h3 id="jp" style={{ margin: "2px 0", fontFamily: serif, fontSize: 22, color: C.ink }}>Contribute to an ongoing idea</h3>
        <ul style={{ fontSize: 13, paddingLeft: 18 }}><li>Explore proposals you can see</li><li>Suggest refinements or methods in the discussion</li><li>Join as a collaborator</li></ul>
        <a href="#browse" style={{ display: "inline-block", padding: "8px 16px", borderRadius: 10, background: C.ink, color: C.paper, textDecoration: "none" }}>Browse existing proposals →</a></section>
      <aside style={card} aria-label="How to choose"><h3 style={{ margin: 0, fontFamily: serif, color: C.ink }}>How to choose?</h3>
        <p style={{ fontSize: 13 }}><strong>Start a new proposal</strong> if you have a specific question or see a blind spot that needs a new approach. <strong>Join an existing one</strong> if you find an idea that matches your interests or can add local knowledge or skills.</p>
        <p style={{ fontSize: 12, color: C.muted }}>Inviting specific people to a proposal is not yet available.</p></aside>
    </div>
    <section id="browse" aria-labelledby="eb" style={{ marginTop: 18 }}>
      <h2 id="eb" style={{ fontFamily: serif, fontSize: 24, color: C.ink, margin: "0 0 8px" }}>Explore existing proposals</h2>
      <div role="group" aria-label="Filter by theme" style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
        <button type="button" aria-pressed={!theme} onClick={() => setTheme(undefined)} style={{ padding: "6px 14px", borderRadius: 999, border: `1px solid ${C.line}`, background: !theme ? C.ink : "transparent", color: !theme ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit" }}>All proposals ({all.data?.length ?? 0})</button>
        {THEMES.map(([k, l]) => <button key={k} type="button" aria-pressed={theme === k} onClick={() => setTheme(k)} style={{ padding: "6px 14px", borderRadius: 999, border: `1px solid ${C.line}`, background: theme === k ? C.ink : "transparent", color: theme === k ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit" }}>{l} ({count(k)})</button>)}</div>
      {all.isLoading ? <Spinner label="Loading proposals…" /> : all.error ? <ErrorMessage error={all.error} />
        : rows.length === 0 ? <p style={{ ...card, fontSize: 13 }}>No proposals to show. Only proposals in investigations you can see are listed, so guests see none. Start one above.</p>
        : <ul style={{ padding: 0, margin: 0, display: "grid", gap: 10, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>{rows.map((p) => <Row key={p.id} p={p} />)}</ul>}
    </section></Frame>;
}

const METHODS = ["FIELD_ACOUSTIC_MONITORING", "REMOTE_SENSING", "GROUND_TRUTH_SURVEY", "WATER_QUALITY_SAMPLING", "COMMUNITY_OBSERVATION", "EXPLORATORY", "OTHER"];
const field = { display: "block", width: "100%", boxSizing: "border-box", padding: 8, border: `1px solid ${C.line}`, borderRadius: 8, fontFamily: "inherit", marginTop: 4 } as const;
export function ProposalDesignPage() {
  const nav = useNavigate();
  const signedIn = useSession()?.authenticated === true;
  const invs = useQuery({ queryKey: ["investigations"], queryFn: investigationsApi.list, enabled: signedIn });
  const [f, setF] = useState({ inv: "", question: "", method: "EXPLORATORY", desc: "", theme: "OTHER", freq: "", dur: "", equip: "", valid: "" });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const create = useMutation({
    mutationFn: () => proposalsApi.create({ investigation_id: f.inv, question: f.question.trim(), target_variables: {},
      proposed_method: { type: f.method, description: f.desc.trim(), theme: f.theme, is_exploratory: f.method === "EXPLORATORY" } as never,
      ...(f.freq.trim() ? { proposed_frequency: f.freq.trim() } : {}), ...(f.dur.trim() ? { proposed_duration: f.dur.trim() } : {}),
      ...(f.equip.trim() ? { equipment_or_source: f.equip.trim() } : {}), ...(f.valid.trim() ? { validation_requirements: f.valid.trim() } : {}) }),
    onSuccess: (r) => nav(`/proposals/${r.proposal_id}`),
  });
  return <Frame back={{ to: "/proposals", label: "Back to the studio" }}>
    <section style={card} aria-labelledby="dp"><h2 id="dp" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 24, color: C.ink }}>Propose a new way to observe</h2>
      {!signedIn ? <p role="status" style={{ fontSize: 13 }}>Sign in to write a proposal. Nothing is stored for guests.</p> :
        <form onSubmit={(e) => { e.preventDefault(); create.mutate(); }} style={{ display: "grid", gap: 10, maxWidth: 640 }}>
          <label style={{ fontSize: 13 }}>Which investigation is this for? *<select required value={f.inv} onChange={set("inv")} style={field}><option value="">Choose…</option>{invs.data?.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}</select></label>
          <label style={{ fontSize: 13 }}>Research question or blind spot *<textarea required rows={3} maxLength={1000} value={f.question} onChange={set("question")} style={field} placeholder="What additional observation would address a known gap?" /></label>
          <label style={{ fontSize: 13 }}>Theme<select value={f.theme} onChange={set("theme")} style={field}>{THEMES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
          <label style={{ fontSize: 13 }}>Approach<select value={f.method} onChange={set("method")} style={field}>{METHODS.map((m) => <option key={m} value={m}>{m.replaceAll("_", " ").toLowerCase()}</option>)}</select></label>
          <label style={{ fontSize: 13 }}>Describe the observation approach *<textarea required rows={3} maxLength={2000} value={f.desc} onChange={set("desc")} style={field} /></label>
          <div style={{ display: "grid", gap: 8, gridTemplateColumns: "1fr 1fr" }}><label style={{ fontSize: 13 }}>How often (optional)<input value={f.freq} onChange={set("freq")} style={field} /></label><label style={{ fontSize: 13 }}>For how long (optional)<input value={f.dur} onChange={set("dur")} style={field} /></label></div>
          <label style={{ fontSize: 13 }}>Equipment or data source (optional)<input value={f.equip} onChange={set("equip")} style={field} /></label>
          <label style={{ fontSize: 13 }}>How would results be checked? (optional)<input value={f.valid} onChange={set("valid")} style={field} /></label>
          <p style={{ fontSize: 11, color: C.muted, margin: 0 }}>Unknown values stay blank, not zero. Saving creates the proposal in your investigation, visible to the people who can see it. Inviting specific collaborators is not yet available; others can join from the studio.</p>
          <button type="submit" disabled={create.isPending || !f.inv || !f.question.trim() || !f.desc.trim()} style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", width: "fit-content" }}>{create.isPending ? "Saving…" : "Create proposal"}</button>
          {create.error && <ErrorMessage error={create.error} />}</form>}</section></Frame>;
}

export function ProposalWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const signedIn = useSession()?.authenticated === true;
  const p = useQuery({ queryKey: ["proposal", id], queryFn: () => collabApi.get(id!) });
  const d = useQuery({ queryKey: ["proposal-discussion", id], queryFn: () => collabApi.discussion(id!) });
  const [text, setText] = useState("");
  const refresh = () => { void qc.invalidateQueries({ queryKey: ["proposal-discussion", id] }); void qc.invalidateQueries({ queryKey: ["proposal-browse"] }); };
  const join = useMutation({ mutationFn: () => collabApi.join(id!), onSuccess: refresh });
  const leave = useMutation({ mutationFn: () => collabApi.leave(id!), onSuccess: refresh });
  const say = useMutation({ mutationFn: () => collabApi.say(id!, text.trim()), onSuccess: () => { setText(""); refresh(); } });
  const x = p.data;
  return <Frame back={{ to: "/proposals", label: "Back to the studio" }}>
    {p.isLoading ? <Spinner label="Loading the proposal…" /> : p.error ? <ErrorMessage error={p.error} /> : x && (
      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <section style={card} aria-labelledby="pw"><div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>{chip(themeName(x.proposed_method.theme ?? null))}{chip(STATUS_WORDS[x.status] ?? x.status)}</div>
          <h2 id="pw" style={{ margin: "6px 0", fontFamily: serif, fontSize: 26, color: C.ink }}>{x.question}</h2>
          <dl style={{ fontSize: 13, margin: 0, display: "grid", gap: 4 }}>
            <div><dt style={{ fontWeight: 600, display: "inline" }}>Approach: </dt><dd style={{ display: "inline", margin: 0 }}>{x.proposed_method.type?.replaceAll("_", " ").toLowerCase() ?? "not stated"}. {x.proposed_method.description}</dd></div>
            <div><dt style={{ fontWeight: 600, display: "inline" }}>How often: </dt><dd style={{ display: "inline", margin: 0 }}>{x.proposed_frequency ?? "not specified"}</dd></div>
            <div><dt style={{ fontWeight: 600, display: "inline" }}>For how long: </dt><dd style={{ display: "inline", margin: 0 }}>{x.proposed_duration ?? "not specified"}</dd></div>
            <div><dt style={{ fontWeight: 600, display: "inline" }}>Equipment or source: </dt><dd style={{ display: "inline", margin: 0 }}>{x.equipment_or_source ?? "not specified"}</dd></div>
            <div><dt style={{ fontWeight: 600, display: "inline" }}>How results would be checked: </dt><dd style={{ display: "inline", margin: 0 }}>{x.validation_requirements ?? "not specified"}</dd></div></dl>
          <p style={{ fontSize: 11, color: C.muted }}>A proposal is a plan, not a result. Accepting it does not mean any observation was made.</p>
          <Link to={`/investigations/${x.investigation_id}`} style={{ color: C.warn, fontSize: 13 }}>Open the investigation →</Link></section>
        <section style={card} aria-labelledby="pd"><h3 id="pd" style={{ margin: 0, fontFamily: serif, fontSize: 20, color: C.ink }}>Collaborators and discussion</h3>
          <p style={{ fontSize: 12, color: C.body }}>{d.data?.collaborators ?? 0} collaborator{d.data?.collaborators === 1 ? "" : "s"}. Joining lets you take part in the discussion; it does not let you change the proposal or the investigation.</p>
          {signedIn && d.data && (d.data.joined
            ? <button type="button" onClick={() => leave.mutate()} disabled={leave.isPending} style={{ fontFamily: "inherit" }}>Leave this proposal</button>
            : <button type="button" onClick={() => join.mutate()} disabled={join.isPending} style={{ padding: "6px 14px", borderRadius: 8, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit" }}>Join as a collaborator</button>)}
          {!signedIn && <p role="status" style={{ fontSize: 12 }}>Sign in to join or take part in the discussion.</p>}
          {(join.error || leave.error) && <ErrorMessage error={(join.error ?? leave.error)!} />}
          <ul aria-label="Discussion" style={{ listStyle: "none", padding: 0, margin: "10px 0", display: "grid", gap: 8 }}>
            {d.data?.messages.length ? d.data.messages.map((m) => <li key={m.id} style={{ fontSize: 13 }}><strong>{m.author}</strong> <span style={{ fontSize: 11, color: C.muted }}>{m.created_at.slice(0, 10)}</span><div>{m.body}</div></li>) : <li style={{ fontSize: 13, color: C.muted }}>No discussion yet.</li>}</ul>
          {signedIn && <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) say.mutate(); }} style={{ display: "flex", gap: 8 }}>
            <input aria-label="Add to the discussion" value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} placeholder="Add to the discussion…" style={{ flex: 1, padding: 8, border: `1px solid ${C.line}`, borderRadius: 8, fontFamily: "inherit" }} />
            <button type="submit" disabled={!text.trim() || say.isPending} style={{ padding: "8px 14px", borderRadius: 8, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit" }}>Send</button></form>}
          {say.error && <ErrorMessage error={say.error} />}</section>
      </div>)}</Frame>;
}
