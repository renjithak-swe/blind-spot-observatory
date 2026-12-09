// Consent, disclosure preview, photographs, submission and discard for a draft. Shared by the generic
// draft workspace and the pathway screens (07-10), so the rules live in one place.
import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { draftsApi, type Draft } from "./api";
import { ConsentControls } from "./ConsentControls";
import { AssetUploader } from "./AssetUploader";
import { usePreview } from "./usePreview";
import { Link } from "react-router-dom";
import { card } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { C } from "../explore/pages/PlaceObservatoryPage";

export function DraftSharePanel({ cid, draft, dirty, onDiscarded }: { cid: string; draft: Draft; dirty: boolean; onDiscarded: () => void }) {
  const qc = useQueryClient();
  const pv = usePreview(cid, true);
  const [confirmDiscard, setConfirmDiscard] = useState(false);
  const discard = useMutation({ mutationFn: () => draftsApi.discard(cid), onSuccess: () => { void qc.invalidateQueries({ queryKey: ["my-drafts"] }); onDiscarded(); } });
  const submit = useMutation({ mutationFn: () => draftsApi.submit(cid), onSuccess: () => { void qc.invalidateQueries({ queryKey: ["draft", cid] }); void qc.invalidateQueries({ queryKey: ["draft-preview", cid] }); } });
  const submitted = draft.status !== "DRAFT";
  return (
      <section style={card} aria-label="Consent, preview and submission">
            {!submitted && <ConsentControls draftId={cid} current={draft.consent} />}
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
                {draft.ineligible_reasons.length > 0 && <ul aria-label="Before you can submit" style={{ margin: "0 0 8px", paddingLeft: 18, fontSize: 12, color: C.body }}>{draft.ineligible_reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
                <button type="button" disabled={draft.ineligible_reasons.length > 0 || !!dirty || submit.isPending} onClick={() => submit.mutate()}
                  style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", cursor: draft.ineligible_reasons.length || dirty ? "not-allowed" : "pointer" }}>Submit</button>
                {dirty && <span style={{ marginLeft: 8, fontSize: 12 }}>Save your changes first.</span>}
                <p style={{ fontSize: 11, color: C.muted }}>Submitting does not publish it and is not a scientific judgement. It becomes visible only to what you allowed above, and stays “not reviewed” until reviewed.</p>
                {submit.error && <ErrorMessage error={submit.error} />}
              </div>
            ) : <p role="status" style={{ fontSize: 13 }}>Submitted. Digest <code>{(draft as unknown as { submitted_digest?: string }).submitted_digest?.slice(0, 12) ?? ""}</code>. Review state: not reviewed. <Link to={`/review/contributions/${cid}`} style={{ color: C.warn }}>Open the review record →</Link></p>}
                <AssetUploader draftId={cid} locked={submitted} />
            {!submitted && (
              <div style={{ marginTop: 12 }}>
                {!confirmDiscard
                  ? <button type="button" onClick={() => setConfirmDiscard(true)} style={{ background: "none", border: "none", color: "#9B2C2C", cursor: "pointer", fontFamily: "inherit", fontSize: 12 }}>Discard this draft…</button>
                  : <span role="alertdialog" aria-label="Confirm discard" style={{ fontSize: 12 }}>Delete this private draft, its saved revisions, photographs and consent choices? This cannot be undone.{" "}
                      <button type="button" onClick={() => discard.mutate()}>Yes, discard</button> <button type="button" onClick={() => setConfirmDiscard(false)}>Keep it</button></span>}
                {discard.error && <ErrorMessage error={discard.error} />}
              </div>)}
            <p style={{ fontSize: 11, color: C.muted, marginTop: 10 }}>On a shared device: sign out when you finish. Drafts are kept on the server under your account, not in this browser.</p>
      </section>
  );
}
