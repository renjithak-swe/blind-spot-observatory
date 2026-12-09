// pathway screens: one authoring screen per pathway. The person writes, saves a private draft explicitly,
// then chooses consent, previews who would see it and submits (shared DraftSharePanel). Nothing is created
// by navigating here.
import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { draftsApi } from "../drafts/api";
import { DraftSharePanel } from "../drafts/DraftSharePanel";
import { investigationsApi } from "../investigations/api";
import { BeyondVisibleForm, FieldNotebookForm, LivingSystemsForm, ResearchStudioForm, type Content } from "./PathwayForms";
import { pathwayBySlug, RESEARCH_KINDS } from "./pathways";
import { ScreenShell, card } from "../../shared/components/ScreenShell";
import { EditorialImage } from "../../shared/components/EditorialImage";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { useSession } from "../../shared/api/useSession";
import { C } from "../explore/pages/PlaceObservatoryPage";

// jsonb does not keep key order, so compare content independent of it.
const canon = (v: unknown): string => JSON.stringify(v, (_k, x) => (x && typeof x === "object" && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => a.localeCompare(b))) : x));

const DEFAULTS: Record<string, Content> = {
  "field-notebook": { pathway: "field_notebook", motive: "CHANGED", account: "" },
  "research-studio": { pathway: "research_studio", kind: "METHODOLOGICAL_LIMITATION", title: "", account: "" },
  "beyond-the-visible": { pathway: "beyond_visible", medium: "VISUAL", account: "", rights_confirmed: false },
  "living-systems": { pathway: "living_systems", survey_area: "", method: "VISUAL_TRANSECT", protect_sensitive: true, observations: [] },
};

export function PathwayPage() {
  const { slug = "", cid } = useParams<{ slug: string; cid?: string }>();
  const p = pathwayBySlug(slug);
  const nav = useNavigate();
  const qc = useQueryClient();
  const signedIn = useSession()?.authenticated === true;
  const invs = useQuery({ queryKey: ["investigations"], queryFn: investigationsApi.list, enabled: signedIn && !cid });
  const draft = useQuery({ queryKey: ["draft", cid], queryFn: () => draftsApi.get(cid!), enabled: signedIn && !!cid });
  const [c, setC] = useState<Content | null>(null);
  const [inv, setInv] = useState("");
  const [cls, setCls] = useState(p?.epistemicClass ?? "");
  const [conflict, setConflict] = useState(false);
  useEffect(() => { if (draft.data && c === null) setC(draft.data.content as Content); }, [draft.data, c]);
  if (!p) return <Navigate to="/perspectives" replace />;
  const content = c ?? DEFAULTS[slug];
  const set = (k: string, v: unknown) => setC({ ...content, [k]: v });
  const kindType = RESEARCH_KINDS.find(([k]) => k === content.kind)?.[2];
  const type = slug === "research-studio" ? (kindType ?? p.contributionType) : p.contributionType;
  const created = !!cid;
  const submitted = !!draft.data && draft.data.status !== "DRAFT";
  const dirty = !!draft.data && c !== null && canon(c) !== canon(draft.data.content);

  const create = useMutation({ mutationFn: () => draftsApi.create(inv, type, cls, content), onSuccess: (r) => nav(`/perspectives/${slug}/${r.contribution_id}`, { replace: true }) });
  const save = useMutation({
    mutationFn: () => draftsApi.save(cid!, draft.data!.revision, content),
    onSuccess: () => { setConflict(false); void qc.invalidateQueries({ queryKey: ["draft", cid] }); void qc.invalidateQueries({ queryKey: ["draft-preview", cid] }); },
    onError: (e: Error) => { try { if (JSON.parse(e.message).error === "revision_conflict") setConflict(true); } catch { /* shown below */ } },
  });
  const Form = slug === "field-notebook" ? <FieldNotebookForm c={content} set={set} locked={submitted} />
    : slug === "research-studio" ? <ResearchStudioForm c={content} set={set} locked={submitted} created={created} />
    : slug === "beyond-the-visible" ? <BeyondVisibleForm c={content} set={set} locked={submitted} /> : <LivingSystemsForm c={content} set={set} locked={submitted} />;

  return (
    <ScreenShell back={{ to: "/perspectives", label: "Back to perspectives" }} kicker={p.kicker} title={p.kicker} subtitle={p.blurb} railPath="/perspectives">
      <EditorialImage id={p.image} sizes="(max-width: 760px) 100vw, 900px" style={{ borderRadius: 14, aspectRatio: "5 / 1", marginBottom: 14 }} />
      {!signedIn ? <p role="status" style={{ ...card, fontSize: 13 }}>Sign in to write a contribution. Nothing is stored for guests, and nothing is shared until you choose.</p>
        : cid && draft.isLoading ? <Spinner label="Loading your draft…" /> : cid && draft.error ? <ErrorMessage error={draft.error} /> : (
        <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", alignItems: "start" }}>
          <section style={{ ...card, minWidth: 0 }} aria-label="Your contribution">
            {!created && <>
              <label style={{ fontSize: 13 }}>Which investigation is this for?
                <select value={inv} onChange={(e) => setInv(e.target.value)} style={{ display: "block", padding: 8, marginTop: 4, minWidth: 240 }}><option value="">Choose…</option>{invs.data?.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}</select></label>
              {invs.error && <ErrorMessage error={invs.error} />}
              {invs.data?.length === 0 && <p style={{ fontSize: 12 }}>You have no investigation yet. <Link to="/map" style={{ color: C.warn }}>Select a place to start one</Link>.</p>}
              {p.classes.length > 1 && <label style={{ fontSize: 13, display: "block", margin: "8px 0" }}>What kind of knowledge is this?
                <select value={cls} onChange={(e) => setCls(e.target.value)} style={{ display: "block", padding: 8, marginTop: 4 }}>{p.classes.map((k) => <option key={k} value={k}>{k.charAt(0) + k.slice(1).toLowerCase()}</option>)}</select>
                <span style={{ fontSize: 11, color: C.muted }}>Your own description. Review is a separate step and does not change it.</span></label>}
            </>}
            {Form}
            <div style={{ marginTop: 12 }}>
              {!submitted && (created
                ? <button type="button" disabled={!dirty || save.isPending} onClick={() => save.mutate()} style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", cursor: dirty ? "pointer" : "not-allowed" }}>{save.isPending ? "Saving…" : "Save draft"}</button>
                : <button type="button" disabled={!inv || create.isPending} onClick={() => create.mutate()} style={{ padding: "8px 16px", borderRadius: 10, border: "none", background: C.ink, color: C.paper, fontFamily: "inherit", cursor: inv ? "pointer" : "not-allowed" }}>{create.isPending ? "Saving…" : "Save as private draft"}</button>)}
              {dirty && <span style={{ marginLeft: 8, fontSize: 12, color: C.warn }}>Unsaved changes</span>}
              {!created && !inv && <span style={{ marginLeft: 8, fontSize: 12, color: C.muted }}>Choose an investigation first.</span>}
              {conflict && <div role="alert" style={{ marginTop: 8, fontSize: 12 }}>This draft changed elsewhere; nothing was overwritten. <button type="button" onClick={() => { setC(null); setConflict(false); void qc.invalidateQueries({ queryKey: ["draft", cid] }); }}>Load the newer version</button></div>}
              {(create.error || (save.error && !conflict)) && <ErrorMessage error={(create.error ?? save.error)!} />}
            </div>
          </section>
          <div style={{ minWidth: 0 }}>
            {draft.data && cid ? <DraftSharePanel cid={cid} draft={draft.data} dirty={dirty} onDiscarded={() => nav("/perspectives")} />
              : <section style={card}><h3 style={{ margin: 0, fontSize: 16, color: C.ink }}>Visibility and consent</h3><p style={{ fontSize: 13 }}>Save your words as a private draft first. Then you choose who may see them, how you are credited and what location is shared, preview the result, add photographs and submit.</p></section>}
          </div>
        </div>)}
    </ScreenShell>
  );
}
