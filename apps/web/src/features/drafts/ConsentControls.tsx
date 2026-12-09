// Reusable (Field Notebook, Research Studio, Beyond the Visible, Living Systems, Question Lab): explicit,
// deny-by-default consent choices from the server's PROVISIONAL vocabulary. Nothing is pre-selected.
// Authentication identity is not public attribution: the person picks how they are credited.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { draftsApi, type Consent } from "./api";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { C } from "../explore/pages/PlaceObservatoryPage";

const empty: Consent = { permitted_purposes: [], permitted_audiences: [], attribution_policy: null, spatial_precision_policy: null };

export function ConsentControls({ draftId, current }: { draftId: string; current: Consent | null }) {
  const qc = useQueryClient();
  const { data: o } = useQuery({ queryKey: ["consent-options"], queryFn: draftsApi.options, staleTime: 300_000 });
  const [c, setC] = useState<Consent>(current ?? empty);
  const save = useMutation({
    mutationFn: () => draftsApi.consent(draftId, c),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["draft", draftId] }); void qc.invalidateQueries({ queryKey: ["draft-preview", draftId] }); },
  });
  if (!o) return null;
  const toggle = (k: "permitted_purposes" | "permitted_audiences", v: string) =>
    setC({ ...c, [k]: c[k].includes(v) ? c[k].filter((x) => x !== v) : [...c[k], v] });
  const group = (legend: string, entries: Record<string, string>, k: "permitted_purposes" | "permitted_audiences") => (
    <fieldset style={{ border: 0, padding: 0, margin: "0 0 10px" }}>
      <legend style={{ fontSize: 13, color: C.ink, fontWeight: 600 }}>{legend}</legend>
      {Object.entries(entries).map(([v, label]) => {
        const off = v === "PUBLIC" && !o.public_publishing_enabled;
        return <label key={v} style={{ display: "block", fontSize: 12, color: off ? C.muted : C.body }}>
          <input type="checkbox" disabled={off} checked={c[k].includes(v)} onChange={() => toggle(k, v)} /> {label}</label>;
      })}
    </fieldset>
  );
  const radio = (legend: string, entries: Record<string, string>, k: "attribution_policy" | "spatial_precision_policy") => (
    <fieldset style={{ border: 0, padding: 0, margin: "0 0 10px" }}>
      <legend style={{ fontSize: 13, color: C.ink, fontWeight: 600 }}>{legend}</legend>
      {Object.entries(entries).map(([v, label]) => (
        <label key={v} style={{ display: "block", fontSize: 12, color: C.body }}>
          <input type="radio" name={k} checked={c[k] === v} onChange={() => setC({ ...c, [k]: v })} /> {label}</label>
      ))}
    </fieldset>
  );
  return (
    <section aria-labelledby="consent-h" style={{ marginTop: 12 }}>
      <h3 id="consent-h" style={{ margin: "0 0 4px", fontSize: 16, color: C.ink }}>Who may see this, and how you are credited</h3>
      <p role="note" style={{ fontSize: 11, color: C.muted, margin: "0 0 8px" }}>{o.note} Nothing is chosen for you; until you choose and submit, only you can see this draft.</p>
      {group("Why it may be used", o.purposes, "permitted_purposes")}
      {group("Who may see it", o.audiences, "permitted_audiences")}
      {radio("How you are credited", o.attribution, "attribution_policy")}
      {radio("What location is shared", o.spatial_precision, "spatial_precision_policy")}
      <p style={{ fontSize: 11, color: C.muted }}>Not allowed in this version, and not selectable: redistribution, derivative use, AI processing.</p>
      <button type="button" onClick={() => save.mutate()} disabled={save.isPending} style={{ padding: "7px 14px", borderRadius: 8, border: `1px solid ${C.ink}`, background: "transparent", color: C.ink, cursor: "pointer", fontFamily: "inherit" }}>
        {save.isPending ? "Saving choices…" : "Save my choices"}
      </button>
      {save.isSuccess && <span role="status" style={{ marginLeft: 8, fontSize: 12 }}>Choices saved.</span>}
      {save.error && <ErrorMessage error={save.error} />}
    </section>
  );
}
