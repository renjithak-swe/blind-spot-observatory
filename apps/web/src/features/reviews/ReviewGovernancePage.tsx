// Screen 14 Review, Dialogue & Governance (14-governance.jpg). Three views as routes: My contributions
// (/review), Review & dialogue (/review/queue, reviewers only), Observatory governance (/review/governance);
// the review record is /review/contributions/:cid. Policies that do not exist yet are marked "not yet
// established", never invented. A reply in the dialogue is not a verdict: review outcomes stay separate.
import { useState } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dialogueApi, reviewsApi, type MyContribution } from "./api";
import { ReviewPanel } from "./components/ReviewPanel";
import { ScreenShell, card, darkCard, serif } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { useSession } from "../../shared/api/useSession";
import { C } from "../explore/pages/PlaceObservatoryPage";

const TYPE: Record<string, string> = { OBSERVATION: "Observation", INTERPRETATION: "Interpretation", CHALLENGE: "Challenge", PROPOSAL: "Proposal", NARRATIVE: "Narrative" };
const EPI: Record<string, string> = { EMPIRICAL: "Empirical", INFERRED: "Inferred", SITUATED: "Situated knowledge", SPECULATIVE: "Speculative" };
// Review state and status are shown as the two separate facts they are.
const STATUS: Record<string, string> = { SUBMITTED: "Submitted", UNDER_REVIEW: "Under review", ACCEPTED: "Accepted", NEEDS_REVISION: "Clarification requested", REJECTED: "Declined", RESTRICTED: "Restricted", WITHDRAWAL_REQUESTED: "Withdrawal requested", WITHDRAWN: "Withdrawn", PARTIALLY_WITHDRAWN: "Partly withdrawn" };
const REVIEW: Record<string, string> = { NOT_REVIEWED: "Not reviewed", UNDER_REVIEW: "Under review", REVIEWED: "Reviewed", DISPUTED: "Disputed", WITHDRAWN: "Withdrawn" };
const OUTCOME: Record<string, string> = { ACCEPTED: "Reviewer: accepted", NEEDS_REVISION: "Reviewer asks for clarification", REJECTED: "Reviewer: declined", DISPUTED: "Reviewer: disputed", RESTRICTED: "Reviewer: restricted" };
const STAGES = [["SUBMITTED", "Contribution submitted"], ["UNDER_REVIEW", "Context-appropriate review"], ["DONE", "Publish with context · Request clarification · Restrict or decline"], ["ONGOING", "Ongoing stewardship: dialogue, revisions, withdrawal"]] as const;
const chip = (t: string, warn = false) => <span style={{ fontSize: 11, padding: "2px 9px", borderRadius: 999, background: warn ? "#F6E4C4" : C.sel, color: C.ink, border: `1px solid ${C.line}` }}>{t}</span>;
const when = (iso: string) => iso.slice(0, 10);

function Tabs({ reviewer }: { reviewer: boolean }) {
  const t = (to: string, a: string, b: string, end = false) => (
    <NavLink to={to} end={end} style={({ isActive }) => ({ ...(isActive ? darkCard : card), padding: "12px 16px", textDecoration: "none", display: "block", flex: "1 1 220px", color: isActive ? C.paper : C.ink })}>
      <strong style={{ fontFamily: serif, fontSize: 17 }}>{a}</strong><div style={{ fontSize: 12, opacity: 0.85 }}>{b}</div></NavLink>);
  return <nav aria-label="Review sections" style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 14 }}>
    {t("/review", "My contributions", "Track, respond and manage your submissions", true)}
    {t("/review/queue", "Review & dialogue", reviewer ? "Contributions waiting for your review" : "For assigned reviewers; contributors reply from their record")}
    {t("/review/governance", "Observatory governance", "Policies, roles and how decisions are made")}
  </nav>;
}

function Frame({ children }: { children: React.ReactNode }) {
  return <ScreenShell back={{ to: "/investigations", label: "Back to investigations" }} kicker="Review, dialogue & governance" title="How do we care for shared knowledge?" subtitle="Transparent review, respectful dialogue and collective stewardship." railPath="/review">{children}</ScreenShell>;
}

function Row({ c }: { c: MyContribution }) {
  return <li style={{ ...card, listStyle: "none" }}>
    <Link to={`/review/contributions/${c.id}`} style={{ fontFamily: serif, fontSize: 18, color: C.ink }}>{TYPE[c.contribution_type] ?? c.contribution_type} · {when(c.created_at)}</Link>
    <div style={{ margin: "4px 0", display: "flex", gap: 6, flexWrap: "wrap" }}>{chip(STATUS[c.status] ?? c.status, c.status === "NEEDS_REVISION")}{chip(REVIEW[c.review_state] ?? c.review_state)}{chip(EPI[c.epistemic_class] ?? c.epistemic_class)}{c.latest_outcome && chip(OUTCOME[c.latest_outcome] ?? c.latest_outcome, c.latest_outcome === "NEEDS_REVISION")}{c.messages > 0 && chip(`Dialogue (${c.messages})`)}</div>
    <p style={{ margin: 0, fontSize: 13, color: C.body }}>{c.snippet || "(no text)"}</p>
    <div style={{ fontSize: 11, color: C.muted }}>in {c.investigation_title}</div></li>;
}

function SignInNote() { return <p role="status" style={{ ...card, fontSize: 13 }}>Sign in to see your contributions. Nothing here is visible to guests.</p>; }

export function MyContributionsPage() {
  const signedIn = useSession()?.authenticated === true;
  const q = useQuery({ queryKey: ["my-contributions"], queryFn: dialogueApi.mine, enabled: signedIn });
  return <Frame><Tabs reviewer={false} />
    {!signedIn ? <SignInNote /> : q.isLoading ? <Spinner label="Loading your contributions…" /> : q.error ? <ErrorMessage error={q.error} />
      : !q.data?.length ? <p style={{ ...card, fontSize: 13 }}>You have not submitted a contribution yet. Drafts stay private under “My private drafts” in an investigation.</p>
      : <ul style={{ padding: 0, margin: 0, display: "grid", gap: 10 }}>{q.data.map((c) => <Row key={c.id} c={c} />)}</ul>}</Frame>;
}

export function ReviewQueuePage() {
  const signedIn = useSession()?.authenticated === true;
  const q = useQuery({ queryKey: ["review-queue"], queryFn: dialogueApi.queue, enabled: signedIn });
  return <Frame><Tabs reviewer />
    {!signedIn ? <SignInNote /> : q.isLoading ? <Spinner label="Loading the queue…" /> : q.error ? <ErrorMessage error={q.error} />
      : !q.data?.length ? <p style={{ ...card, fontSize: 13 }}>Nothing is waiting for you. A steward assigns reviewers to an investigation; you only see contributions there, never your own, and only what contributors consented to share.</p>
      : <ul style={{ padding: 0, margin: 0, display: "grid", gap: 10 }}>{q.data.map((c) => <li key={c.id} style={{ ...card, listStyle: "none" }}>
          <Link to={`/review/contributions/${c.id}`} style={{ fontFamily: serif, fontSize: 18, color: C.ink }}>{TYPE[c.contribution_type] ?? c.contribution_type} · {when(c.created_at)}</Link>
          <div style={{ margin: "4px 0" }}>{chip(STATUS[c.status] ?? c.status)} {chip(`you review as: ${c.reviewer_role}`)}</div>
          <p style={{ margin: 0, fontSize: 13, color: C.body }}>{c.snippet}</p><div style={{ fontSize: 11, color: C.muted }}>in {c.investigation_title}</div></li>)}</ul>}</Frame>;
}

const GOV: Array<[string, string, string]> = [
  ["Who maintains the observatory", "Not yet established", "No stewardship group has been appointed in this prototype. Stewards are accounts granted a role; there is no community panel yet."],
  ["Reviewer selection", "Partly in place", "A steward assigns a named reviewer to one investigation, with a role label and an optional end date; it can be revoked at once. A rotating, expertise-based panel is not yet established."],
  ["Conflicts of interest", "Partly in place", "A contributor can never review their own contribution, and an investigation's owner cannot be its reviewer. Declarations by reviewers and requests for a different reviewer are not yet built."],
  ["Disputes and appeals", "Not yet available", "A reviewer outcome of “disputed” can be recorded, but there is no appeal process yet."],
  ["Community influence", "Not yet established", "Participatory prioritisation and periodic community reviews need real community authority and are not simulated here."],
  ["Data and intellectual-property protection", "Partly in place", "Consent is explicit and deny-by-default, spatial precision is chosen by the contributor, and a contributor can ask to withdraw; the wording of the policies is provisional and awaiting community and legal review."],
  ["Policy changes", "Not yet established", "No policy has been published, so there is no changelog yet. Changes will be versioned and listed here."],
];

const LIFECYCLE = ["Contribution submitted", "Consent and provenance recorded", "Context-appropriate review", "Publish with context · Request clarification · Restrict or decline", "Ongoing stewardship: dialogue, revisions, withdrawal"];
// What the review rules do today (M09); no aspiration is listed here.
const PRINCIPLES: Array<[string, string]> = [
  ["Context over scores", "A contribution is reviewed for its stated purpose. There is no credibility score."],
  ["Multiple ways of knowing", "Scientific, ecological, artistic and situated contributions keep their own type and epistemic class."],
  ["Visible decisions", "Review state, reviewer feedback and replies stay on the record, within the contributor's consent."],
];

export function GovernancePage() {
  return <Frame><Tabs reviewer={false} />
    <div style={{ display: "flex", flexWrap: "wrap", gap: 14, alignItems: "flex-start" }}>
    <section style={{ ...card, flex: "1 1 260px" }} aria-labelledby="lc"><h2 id="lc" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 22, color: C.ink }}>Contribution lifecycle</h2>
      <p style={{ margin: "0 0 10px", fontSize: 12, color: C.muted }}>From submission to long-term stewardship.</p>
      <ol style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 8, textAlign: "center", fontSize: 13, color: C.ink }}>
        {LIFECYCLE.map((step, i) => <li key={step}>{i > 0 && <div aria-hidden style={{ color: C.muted, marginBottom: 6 }}>↓</div>}<div style={{ background: C.sel, borderRadius: 10, padding: "10px 12px", fontWeight: 600 }}>{step}</div></li>)}
      </ol></section>
    <section style={{ ...card, flex: "2 1 420px" }} aria-labelledby="gv"><h2 id="gv" style={{ margin: "0 0 4px", fontFamily: serif, fontSize: 22, color: C.ink }}>Governance transparency</h2>
      <p style={{ margin: "0 0 10px", fontSize: 12, color: C.muted }}>This page says what exists today. It does not describe policies the observatory has not adopted.</p>
      <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 10 }}>{GOV.map(([h, s, t]) => <li key={h}><strong style={{ color: C.ink }}>{h}</strong> {chip(s, s !== "Partly in place")}<div style={{ fontSize: 13, color: C.body }}>{t}</div></li>)}</ul></section>
    </div>
    <ul aria-label="Principles" style={{ ...card, listStyle: "none", margin: "14px 0 0", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 14 }}>
      {PRINCIPLES.map(([h, t]) => <li key={h}><strong style={{ fontFamily: serif, fontSize: 16, color: C.ink }}>{h}</strong><div style={{ fontSize: 12, color: C.body }}>{t}</div></li>)}
    </ul></Frame>;
}

export function ReviewRecordPage() {
  const { cid } = useParams<{ cid: string }>();
  const qc = useQueryClient();
  const signedIn = useSession()?.authenticated === true;
  const rec = useQuery({ queryKey: ["record", cid], queryFn: () => dialogueApi.record(cid!), enabled: signedIn });
  const dlg = useQuery({ queryKey: ["dialogue", cid], queryFn: () => dialogueApi.messages(cid!), enabled: signedIn, retry: false });
  const reviews = useQuery({ queryKey: ["reviews", cid], queryFn: () => reviewsApi.list(cid!), enabled: signedIn });
  const [tab, setTab] = useState<"dialogue" | "revisions" | "appeals" | "withdrawal">("dialogue");
  const [text, setText] = useState("");
  const send = useMutation({ mutationFn: () => dialogueApi.send(cid!, text.trim()), onSuccess: () => { setText(""); void qc.invalidateQueries({ queryKey: ["dialogue", cid] }); } });
  const revs = useQuery({ queryKey: ["record-revisions", cid], queryFn: () => dialogueApi.revisions(cid!), enabled: signedIn && tab === "revisions", retry: false });
  const [reason, setReason] = useState("OTHER");
  const [notes, setNotes] = useState("");
  const wd = useMutation({ mutationFn: () => reviewsApi.requestWithdrawal(cid!, { reason_category: reason, notes: notes.trim() || undefined }), onSuccess: () => void qc.invalidateQueries({ queryKey: ["record", cid] }) });
  const c = rec.data;
  const latest = reviews.data?.[reviews.data.length - 1];
  const stage = !c ? -1 : c.status === "SUBMITTED" ? 0 : c.status === "UNDER_REVIEW" ? 1 : 2;
  return <Frame><Tabs reviewer={false} />
    {!signedIn ? <SignInNote /> : rec.isLoading ? <Spinner label="Loading the review record…" /> : rec.error ? <ErrorMessage error={rec.error} /> : c && (
      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <div style={{ display: "grid", gap: 14, gridColumn: "span 2", minWidth: 0 }}>
          <section style={card} aria-labelledby="rr"><div style={{ fontSize: 12, color: C.muted }}><Link to="/review" style={{ color: C.muted }}>My contributions</Link> › Review record</div>
            <h2 id="rr" style={{ margin: "4px 0", fontFamily: serif, fontSize: 28, color: C.ink }}>{TYPE[c.contribution_type] ?? c.contribution_type} · {when(c.created_at)}</h2>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>{chip(STATUS[c.status] ?? c.status, c.status === "NEEDS_REVISION")}{chip(REVIEW[c.review_state] ?? c.review_state)}{chip(EPI[c.epistemic_class] ?? c.epistemic_class)}</div>
            <h3 style={{ margin: "12px 0 2px", fontSize: 15, color: C.ink }}>Original contribution</h3>
            <p style={{ margin: 0, fontSize: 14 }}>{c.content.account ?? c.content.text ?? "(no text)"}</p></section>
          <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))" }}>
            <section style={card} aria-labelledby="rc"><h3 id="rc" style={{ margin: "0 0 6px", fontSize: 15, color: C.ink }}>Review checks</h3>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
                <li>{c.current_consent ? `Consent and attribution recorded (credited: ${c.current_consent.attribution_policy ?? "not chosen"})` : "No consent on record"}</li>
                <li>{reviews.data?.length ? `${reviews.data.length} review${reviews.data.length > 1 ? "s" : ""} recorded` : "No review recorded yet"}</li></ul>
              <p style={{ fontSize: 11, color: C.muted, margin: "6px 0 0" }}>Only facts the system holds are listed. Relevance and observation-period questions are asked by reviewers in the dialogue.</p></section>
            <section style={card} aria-labelledby="rf"><h3 id="rf" style={{ margin: "0 0 6px", fontSize: 15, color: C.ink }}>Reviewer feedback</h3>
              {latest ? <><div>{chip(latest.outcome.replaceAll("_", " ").toLowerCase())} <span style={{ fontSize: 11, color: C.muted }}>{latest.reviewer_role} · {when(latest.reviewed_at)}</span></div><p style={{ fontSize: 13 }}>{latest.rationale}</p></> : <p style={{ fontSize: 13, color: C.muted }}>No reviewer feedback yet.</p>}</section>
          </div>
          <section style={card} aria-label="Dialogue, revisions, appeals and withdrawal">
            <div role="tablist" style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
              {(["dialogue", "revisions", "appeals", "withdrawal"] as const).map((k) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
                style={{ padding: "6px 14px", borderRadius: 999, border: `1px solid ${C.line}`, background: tab === k ? C.ink : "transparent", color: tab === k ? C.paper : C.ink, cursor: "pointer", fontFamily: "inherit" }}>
                {k === "dialogue" ? `Dialogue (${dlg.data?.messages.length ?? 0})` : k[0].toUpperCase() + k.slice(1)}</button>)}</div>
            {tab === "dialogue" && (dlg.isLoading ? <Spinner label="Loading dialogue…" /> : dlg.error ? <p role="note" style={{ fontSize: 13 }}>The dialogue is open to the contributor, assigned reviewers and stewards only.</p> : <>
              <ul aria-label="Messages" style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 8 }}>
                {dlg.data?.messages.length ? dlg.data.messages.map((m) => <li key={m.id} style={{ fontSize: 13 }}><strong>{m.mine ? "You" : m.author_role === "CONTRIBUTOR" ? "Contributor" : m.author_role === "REVIEWER" ? "Reviewer" : "Steward"}</strong> <span style={{ color: C.muted, fontSize: 11 }}>{when(m.created_at)}</span><div>{m.body}</div></li>) : <li style={{ fontSize: 13, color: C.muted }}>No messages yet.</li>}</ul>
              {!["WITHDRAWN", "PARTIALLY_WITHDRAWN"].includes(c.status) && <form onSubmit={(e) => { e.preventDefault(); if (text.trim()) send.mutate(); }} style={{ display: "flex", gap: 8, marginTop: 10 }}>
                <input aria-label="Add a reply or clarification" value={text} maxLength={4000} onChange={(e) => setText(e.target.value)} placeholder="Add a reply or clarification…" style={{ flex: 1, padding: 8, border: `1px solid ${C.line}`, borderRadius: 8, fontFamily: "inherit" }} />
                <button type="submit" disabled={!text.trim() || send.isPending} style={{ padding: "8px 16px", borderRadius: 8, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit" }}>Send</button></form>}
              {send.error && <ErrorMessage error={send.error} />}
              <p style={{ fontSize: 11, color: C.muted }}>Replying does not change the review state. Only a recorded review outcome does.</p>
              {dlg.data?.your_role === "REVIEWER" && <ReviewPanel contributionId={cid!} />}</>)}
            {tab === "revisions" && (revs.isLoading ? <Spinner label="Loading revisions…" /> : revs.error ? <p role="note" style={{ fontSize: 13 }}>Revision history is visible to the contributor only.</p> : <ol style={{ fontSize: 13 }}>{revs.data?.map((r) => <li key={r.revision_number}>Revision {r.revision_number}: {r.content.account ?? ""}</li>)}</ol>)}
            {tab === "appeals" && <p role="note" style={{ fontSize: 13 }}>Not yet available. There is no appeal process in this version; the governance page says what exists. To contest a decision today, reply in the dialogue.</p>}
            {tab === "withdrawal" && (wd.isSuccess || c.status === "WITHDRAWAL_REQUESTED" ? <p role="status" style={{ fontSize: 13 }}>Withdrawal requested. Others can no longer see this contribution while a steward reviews what depends on it. It is not deleted until that decision.</p>
              : <form onSubmit={(e) => { e.preventDefault(); wd.mutate(); }} style={{ display: "grid", gap: 8, maxWidth: 420 }}>
                <p style={{ fontSize: 12, margin: 0 }}>You can ask to withdraw this contribution. It stops being visible to others at once; a steward then decides what happens to anything that relied on it.</p>
                <label style={{ fontSize: 12 }}>Reason <select value={reason} onChange={(e) => setReason(e.target.value)} style={{ display: "block" }}>{["CONSENT_WITHDRAWN", "PERSONAL_DATA", "INCORRECT_DATA", "RIGHTS_CONFLICT", "SAFETY_CONCERN", "OTHER"].map((r) => <option key={r} value={r}>{r.replaceAll("_", " ").toLowerCase()}</option>)}</select></label>
                <label style={{ fontSize: 12 }}>Note (optional) <textarea value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} style={{ display: "block", width: "100%", boxSizing: "border-box" }} /></label>
                <button type="submit" disabled={wd.isPending} style={{ padding: "8px 16px", borderRadius: 8, border: `1px solid ${C.ink}`, background: "transparent", color: C.ink, fontFamily: "inherit", width: "fit-content" }}>Request withdrawal</button>
                {wd.error && <ErrorMessage error={wd.error} />}</form>)}
          </section>
        </div>
        <aside style={{ display: "grid", gap: 14, minWidth: 0 }}>
          <section style={card} aria-labelledby="lc"><h3 id="lc" style={{ margin: "0 0 6px", fontFamily: serif, fontSize: 18, color: C.ink }}>Contribution lifecycle</h3>
            <ol style={{ margin: 0, paddingLeft: 18, fontSize: 13, display: "grid", gap: 6 }}>{STAGES.map(([k, l], i) => <li key={k} aria-current={i === stage ? "step" : undefined} style={{ fontWeight: i === stage ? 700 : 400, color: i === stage ? C.ink : C.body }}>{l}</li>)}</ol></section>
          <section style={card}><h3 style={{ margin: "0 0 6px", fontFamily: serif, fontSize: 18, color: C.ink }}>Governance transparency</h3>
            <p style={{ fontSize: 12, margin: 0 }}>Who reviews, how conflicts are handled and what is not yet established: <Link to="/review/governance" style={{ color: C.warn }}>read what exists today →</Link></p></section>
        </aside>
      </div>)}</Frame>;
}
