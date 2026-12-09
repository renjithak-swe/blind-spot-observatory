// Screens 05 (Many Ways of Knowing) and 11 (Question Lab), D-VS-1 slice F (M07).
// Deterministic: a versioned capability registry, no AI. Each group says what it is; a method is a
// possibility, never available data. Situated and creative ways of knowing are not scored or
// translated into measurements. The person's own wording is shown as written and never edited here.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { investigationsApi } from "../investigations/api";
import { questionsApi, type MethodEntry, type Requirements } from "./api";
import { Spinner } from "../../shared/components/Spinner";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { useSession } from "../../shared/api/useSession";

function Method({ m }: { m: MethodEntry }) {
  const measured = m.kind === "measurement" || m.kind === "ecological_survey";
  return (
    <li style={{ marginBottom: 10 }}>
      <strong>{m.label}</strong>
      <div style={{ fontSize: 12 }}>{m.mechanism}</div>
      <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>Spatial: {m.spatial_support}. Time: {m.temporal_support}.</div>
      {m.preconditions.length > 0 && <div style={{ fontSize: 12 }}>Needs: {m.preconditions.join("; ")}</div>}
      {measured && m.limitations.length > 0 && <div style={{ fontSize: 12 }}>Limits: {m.limitations.join("; ")}</div>}
      {measured && m.unsupported_inference.length > 0 && <div style={{ fontSize: 12 }}>Cannot support: {m.unsupported_inference.join("; ")}</div>}
    </li>
  );
}

function Group({ title, note, items, empty }: { title: string; note: string; items: MethodEntry[]; empty: string }) {
  return (
    <section aria-label={title} className="card" style={{ marginBottom: 10 }}>
      <h3 style={{ margin: "0 0 4px", fontSize: 14 }}>{title}</h3>
      <p style={{ margin: "0 0 8px", fontSize: 12, color: "var(--text-secondary)" }}>{note}</p>
      {items.length ? <ul style={{ margin: 0, paddingLeft: 16 }}>{items.map((m) => <Method key={m.id} m={m} />)}</ul>
        : <p style={{ margin: 0, fontSize: 12 }}>{empty}</p>}
    </section>
  );
}

export function WaysOfKnowingPanel({ investigationId, onContribute, onProposals }: {
  investigationId: string; onContribute: () => void; onProposals: () => void;
}) {
  const qc = useQueryClient();
  const canWrite = useSession()?.authenticated === true;  // the server still requires owner or editor (403 is shown)
  const { data: qs } = useQuery({ queryKey: ["investigation-questions", investigationId], queryFn: () => investigationsApi.questions(investigationId) });
  const latest = qs?.original.at(-1);
  const [prop, setProp] = useState<string | null | undefined>(undefined);  // undefined: follow the saved requirement
  const property = prop === undefined ? latest?.requirements?.observable_property ?? null : prop;
  const { data, isLoading, error } = useQuery({ queryKey: ["ways-of-knowing", investigationId, property], queryFn: () => questionsApi.waysOfKnowing(investigationId, property) });

  const [place, setPlace] = useState(""); const [time, setTime] = useState(""); const [scale, setScale] = useState(""); const [missing, setMissing] = useState("");
  const save = useMutation({
    mutationFn: () => {
      const r: Requirements = { place: place.trim() || null, time: time.trim() || null, scale: scale.trim() || null,
        observable_property: property, missing_evidence: missing.split(",").map((s) => s.trim()).filter(Boolean) };
      return questionsApi.addVersion(investigationId, latest!.text, r);
    },
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["investigation-questions", investigationId] }); },
  });

  return (
    <section aria-labelledby="wok-heading" style={{ marginBottom: 24 }}>
      <div className="page-header">
        <h2 id="wok-heading" style={{ fontSize: 16 }}>Many ways of knowing</h2>
        <p>Different ways of knowing a place, each with what it can and cannot tell you. You do not need an answer, or credentials, to ask a question.</p>
      </div>

      <div className="card" style={{ marginBottom: 10 }}>
        <h3 style={{ margin: "0 0 4px", fontSize: 14 }}>Your question</h3>
        {latest ? <blockquote style={{ margin: "0 0 8px" }}>{latest.text}</blockquote> : <p style={{ fontSize: 12 }}>No question is recorded yet.</p>}
        <label className="form-label">
          What does the question concern? (optional)
          <select className="form-select" value={property ?? ""} onChange={(e) => setProp(e.target.value || null)}>
            <option value="">Not chosen</option>
            {data && Object.entries(data.properties).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </label>
        {canWrite && latest && (
          <details>
            <summary style={{ cursor: "pointer", fontSize: 12 }}>Add optional details (saved as a new version; your wording is not changed)</summary>
            <label className="form-label">Place<input className="form-input" maxLength={200} value={place} onChange={(e) => setPlace(e.target.value)} /></label>
            <label className="form-label">Time<input className="form-input" maxLength={200} value={time} onChange={(e) => setTime(e.target.value)} /></label>
            <label className="form-label">Scale<input className="form-input" maxLength={120} value={scale} onChange={(e) => setScale(e.target.value)} /></label>
            <label className="form-label">Evidence you think is missing (comma separated)<input className="form-input" value={missing} onChange={(e) => setMissing(e.target.value)} /></label>
            <button type="button" className="btn-primary" disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? "Saving…" : "Save as an open question"}</button>
            {save.isSuccess && <p role="status" style={{ fontSize: 12 }}>Saved as version {save.data.version_number}.</p>}
            {save.error && <ErrorMessage error={save.error} />}
          </details>
        )}
        {!canWrite && <p style={{ fontSize: 12, margin: "6px 0 0" }}>Sign in as the owner or an editor to save details. You can still explore ways of knowing.</p>}
      </div>

      {isLoading && <Spinner label="Reading the capability registry…" />}
      {error && <ErrorMessage error={error} />}
      {data && (
        <>
          <p role="note" style={{ fontSize: 12 }}>
            Inputs: {data.inputs.evidence_count} registered evidence item(s); {data.inputs.spatial_missingness_assessments} spatial missing-map assessment(s).
            Methods below are possibilities, not data that exists for this place.
          </p>
          <section aria-label="Existing evidence" className="card" style={{ marginBottom: 10 }}>
            <h3 style={{ margin: "0 0 4px", fontSize: 14 }}>Existing evidence in this investigation</h3>
            {data.existing_evidence.length > 0
              ? <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12 }}>{data.existing_evidence.map((e) => <li key={e.id}>{e.title} ({e.evidence_kind}, {e.epistemic_class})</li>)}</ul>
              : <p style={{ margin: 0, fontSize: 12 }}>Nothing is registered in this investigation yet. That says nothing about what exists elsewhere.</p>}
          </section>
          <Group title="Potentially relevant data from connected sources" note="Searchable now; nothing has been retrieved for this question."
            items={data.potentially_relevant_datasets} empty="No connected source is known to inform this." />
          <Group title="Complementary methods, not connected" note="Could add a different view, but this observatory is not connected to them, so nothing was searched."
            items={data.complementary_methods_not_connected} empty="None known for this property." />
          <Group title="Would need fieldwork" note="Needs people and equipment on site."
            items={data.needs_fieldwork} empty="None known for this property." />
          <Group title="Invite different perspectives" note="Lived experience, local history and creative responses are ways of knowing in their own right; they are not measurements."
            items={data.collaboration_opportunities} empty="None for this property." />
          <section aria-label="Unsupported or unresolved" className="card" style={{ marginBottom: 10 }}>
            <h3 style={{ margin: "0 0 4px", fontSize: 14 }}>Unsupported or unresolved</h3>
            {data.unresolved.length ? <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12 }}>{data.unresolved.map((u) => <li key={u}>{u}</li>)}</ul>
              : <p style={{ margin: 0, fontSize: 12 }}>Nothing flagged. That does not mean the question is answerable.</p>}
          </section>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
            <button type="button" className="btn-primary" onClick={onContribute}>Bring a perspective →</button>
            <button type="button" className="btn-secondary" onClick={onProposals}>Explore observation ideas →</button>
          </div>
          <p style={{ fontSize: 11, color: "var(--text-muted)" }}>
            Capability registry {data.registry.version} ({data.registry.validation_status}). {data.registry.validation_note}
          </p>
        </>
      )}
    </section>
  );
}
