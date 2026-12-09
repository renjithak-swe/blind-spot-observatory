// M08 reusable private draft workspace (no original mockup: engineering infrastructure UI that the
// pathway screens 07-11 will embed). Explicit save, revision conflict handling, explicit discard,
// consent, disclosure preview, submission with reasons. Content lives in memory and on the server only:
// no localStorage, so a shared device keeps nothing after sign-out.
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { draftsApi } from "./api";
import { ConsentControls } from "./ConsentControls";
import { AssetUploader } from "./AssetUploader";
import { ScreenShell, card } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { useSession } from "../../shared/api/useSession";
import { C } from "../explore/pages/PlaceObservatoryPage";

export function DraftListPage() {
  const { id } = useParams<{ id: string }>();
  const nav = useNavigate();
  const signedIn = useSession()?.authenticated === true;
  const drafts = useQuery({ queryKey: ["my-drafts"], queryFn: draftsApi.mine, enabled: signedIn });
  const create = useMutation({ mutationFn: () => draftsApi.create(id!, "OBSERVATION", "SITUATED", { account: "" }), onSuccess: (r) => nav(`/investigations/${id}/drafts/${r.contribution_id}`) });
  return (
    <ScreenShell back={{ to: `/investigations/${id}`, label: "Back to the investigation" }} title="My private drafts" subtitle="Only you can see a draft until you choose otherwise.">
      {!signedIn ? <p role="status">Sign in to write a draft. Nothing is stored for guests.</p> : (
        <section style={card}>
          <button type="button" onClick={() => create.mutate()} disabled={create.isPending} style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, cursor: "pointer", fontFamily: "inherit" }}>+ Start a private draft</button>
          <p style={{ fontSize: 11, color: C.muted }}>Starting a draft stores an empty private draft for you on the server; discard it any time.</p>
          {create.error && <ErrorMessage error={create.error} />}
          {drafts.isLoading ? <Spinner label="Loading drafts…" /> : drafts.error ? <ErrorMessage error={drafts.error} />
            : drafts.data?.length ? <ul style={{ paddingLeft: 18 }}>{drafts.data.filter((d) => d.investigation_id === id).map((d) => (
              <li key={d.id}><Link to={`/investigations/${id}/drafts/${d.id}`} style={{ color: C.warn }}>Draft (revision {d.revision})</Link> <span style={{ fontSize: 11, color: C.muted }}>updated {d.updated_at.slice(0, 16)}</span></li>))}</ul>
            : <p style={{ fontSize: 13 }}>You have no private drafts.</p>}
        </section>
      )}
    </ScreenShell>
  );
}

export function DraftWorkspacePage() {
  const { id, cid } = useParams<{ id: string; cid: string }>();
  const nav = useNavigate();
  const qc = useQueryClient();
  const d = useQuery({ queryKey: ["draft", cid], queryFn: () => draftsApi.get(cid!) });
  const pv = useQuery({ queryKey: ["draft-preview", cid], queryFn: () => draftsApi.preview(cid!), enabled: !!d.data });
  const [text, setText] = useState<string | null>(null);
  const [conflict, setConflict] = useState<{ current_revision: number; current_content: { account?: string } } | null>(null);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  useEffect(() => { if (d.data && text === null) setText(d.data.content.account ?? ""); }, [d.data, text]);
  const save = useMutation({
    mutationFn: () => draftsApi.save(cid!, d.data!.revision, { account: text ?? "" }),
    onSuccess: () => { setConflict(null); void qc.invalidateQueries({ queryKey: ["draft", cid] }); },
    onError: (e: Error) => { try { const b = JSON.parse(e.message); if (b.error === "revision_conflict") setConflict(b); } catch { /* shown below */ } },
  });
  const discard = useMutation({ mutationFn: () => draftsApi.discard(cid!), onSuccess: () => { void qc.invalidateQueries({ queryKey: ["my-drafts"] }); nav(`/investigations/${id}/drafts`); } });
  const submit = useMutation({ mutationFn: () => draftsApi.submit(cid!), onSuccess: () => { void qc.invalidateQueries({ queryKey: ["draft", cid] }); void qc.invalidateQueries({ queryKey: ["draft-preview", cid] }); } });
  const dirty = d.data && text !== null && text !== (d.data.content.account ?? "");
  const submitted = d.data?.status !== "DRAFT";

  return (
    <ScreenShell back={{ to: `/investigations/${id}/drafts`, label: "Back to my drafts" }} title="Your draft" subtitle="In your own words. Saved only when you press Save.">
      {d.isLoading ? <Spinner label="Loading…" /> : d.error ? <ErrorMessage error={d.error} /> : d.data && (
        <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
          <section style={card} aria-labelledby="dw-text">
            <h2 id="dw-text" style={{ margin: "0 0 6px", fontSize: 17, color: C.ink }}>What did you observe? <span style={{ fontSize: 11, color: C.muted }}>revision {d.data.revision} · {submitted ? "submitted" : "private draft"}</span></h2>
            <textarea aria-label="Your account" rows={7} maxLength={20000} disabled={submitted} value={text ?? ""} onChange={(e) => setText(e.target.value)}
              style={{ width: "100%", boxSizing: "border-box", padding: 8, fontFamily: "inherit", fontSize: 14, border: `1px solid ${C.line}`, borderRadius: 8 }} />
            <p style={{ fontSize: 11, color: C.muted, margin: "4px 0" }}>This is saved as you wrote it. Nothing here is turned into a measurement.</p>
            {!submitted && <>
              <button type="button" disabled={!dirty || save.isPending} onClick={() => save.mutate()} style={{ padding: "7px 14px", borderRadius: 8, border: "none", background: C.ink, color: C.paper, cursor: dirty ? "pointer" : "not-allowed", fontFamily: "inherit" }}>
                {save.isPending ? "Saving…" : "Save draft"}</button>
              {dirty && <span style={{ marginLeft: 8, fontSize: 12, color: C.warn }}>Unsaved changes</span>}
            </>}
            {save.isSuccess && !dirty && <span role="status" style={{ marginLeft: 8, fontSize: 12 }}>Saved.</span>}
            {conflict && (
              <div role="alert" style={{ marginTop: 8, padding: 8, border: `1px solid ${C.warn}`, borderRadius: 8, fontSize: 12 }}>
                This draft changed elsewhere (now revision {conflict.current_revision}). Nothing was overwritten.
                <div style={{ marginTop: 4 }}>
                  <button type="button" onClick={() => { setText(conflict.current_content.account ?? ""); setConflict(null); void qc.invalidateQueries({ queryKey: ["draft", cid] }); }}>Load the newer version (discard my edit)</button>{" "}
                  <button type="button" onClick={() => { void qc.invalidateQueries({ queryKey: ["draft", cid] }).then(() => setConflict(null)); }}>Keep mine and save again on top</button>
                </div>
              </div>)}
            {save.error && !conflict && <ErrorMessage error={save.error} />}
            <AssetUploader draftId={cid!} locked={submitted} />
            {!submitted && (
              <div style={{ marginTop: 12 }}>
                {!confirmDiscard
                  ? <button type="button" onClick={() => setConfirmDiscard(true)} style={{ background: "none", border: "none", color: "#9B2C2C", cursor: "pointer", fontFamily: "inherit", fontSize: 12 }}>Discard this draft…</button>
                  : <span role="alertdialog" aria-label="Confirm discard" style={{ fontSize: 12 }}>Delete this private draft, its saved revisions and consent choices? This cannot be undone.{" "}
                      <button type="button" onClick={() => discard.mutate()}>Yes, discard</button> <button type="button" onClick={() => setConfirmDiscard(false)}>Keep it</button></span>}
                {discard.error && <ErrorMessage error={discard.error} />}
              </div>)}
            <p style={{ fontSize: 11, color: C.muted, marginTop: 10 }}>On a shared device: sign out when you finish. Drafts are kept on the server under your account, not in this browser.</p>
          </section>

          <section style={card} aria-label="Consent, preview and submission">
            {!submitted && <ConsentControls draftId={cid!} current={d.data.consent} />}
            <section aria-labelledby="dw-prev" style={{ marginTop: 14 }}>
              <h3 id="dw-prev" style={{ margin: "0 0 4px", fontSize: 16, color: C.ink }}>Who would see it</h3>
              {pv.data && <>
                <p style={{ fontSize: 12, color: C.body, margin: "0 0 6px" }}>{pv.data.only_you_can_see_this_now ? "Right now only you can see this." : "Under your consent:"}</p>
                <ul style={{ margin: 0, padding: 0, listStyle: "none", fontSize: 12, color: C.body, display: "grid", gap: 4 }}>
                  {pv.data.audiences.map((a) => <li key={a.audience}><strong style={{ color: C.ink }}>{a.label}</strong>: {a.visible ? `would see your words, credited as “${a.sees?.credited_as}”, location: ${a.sees?.location}` : `would not see it. ${a.reason}.`}</li>)}
                </ul></>}
            </section>
            {!submitted ? (
              <div style={{ marginTop: 14 }}>
                {d.data.ineligible_reasons.length > 0 && <ul aria-label="Before you can submit" style={{ margin: "0 0 8px", paddingLeft: 18, fontSize: 12, color: C.body }}>{d.data.ineligible_reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
                <button type="button" disabled={d.data.ineligible_reasons.length > 0 || !!dirty || submit.isPending} onClick={() => submit.mutate()}
                  style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", cursor: d.data.ineligible_reasons.length || dirty ? "not-allowed" : "pointer" }}>Submit</button>
                {dirty && <span style={{ marginLeft: 8, fontSize: 12 }}>Save your changes first.</span>}
                <p style={{ fontSize: 11, color: C.muted }}>Submitting does not publish it and is not a scientific judgement. It becomes visible only to what you allowed above, and stays “not reviewed” until reviewed.</p>
                {submit.error && <ErrorMessage error={submit.error} />}
              </div>
            ) : <p role="status" style={{ fontSize: 13 }}>Submitted. Digest <code>{(d.data as unknown as { submitted_digest?: string }).submitted_digest?.slice(0, 12) ?? ""}</code>. Review state: not reviewed. <Link to={`/review/contributions/${cid}`} style={{ color: C.warn }}>Open the review record →</Link></p>}
          </section>
        </div>)}
    </ScreenShell>
  );
}
