import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { limitationsApi } from "../api";
import { Spinner } from "../../../shared/components/Spinner";

const CATEGORIES = [
  "DETECTION_CAPABILITY",
  "OBSERVATION_AVAILABILITY",
  "INTERPRETATION_CAPABILITY",
  "PROCESSING",
  "GOVERNANCE",
];

const CAT_LABEL: Record<string, string> = {
  DETECTION_CAPABILITY:     "Detection capability",
  OBSERVATION_AVAILABILITY: "Observation availability",
  INTERPRETATION_CAPABILITY:"Interpretation capability",
  PROCESSING:               "Processing",
  GOVERNANCE:               "Governance",
};

function CreateLimitationForm({
  versionId,
  investigationId,
  onDone,
}: {
  versionId: string;
  investigationId?: string;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [limitType, setLimitType] = useState("");
  const [category, setCategory] = useState("DETECTION_CAPABILITY");
  const [description, setDescription] = useState("");
  const [detectability, setDetectability] = useState("");
  const [method, setMethod] = useState("");
  const [existingId, setExistingId] = useState("");

  const { data: invLimitations } = useQuery({
    queryKey: ["investigation-limitations", investigationId],
    queryFn: () => limitationsApi.listForInvestigation(investigationId!),
    enabled: mode === "existing" && !!investigationId,
  });

  const mutation = useMutation({
    mutationFn: async () => {
      if (mode === "existing" && existingId) {
        await limitationsApi.linkToVersion(existingId, versionId);
        return existingId;
      }
      const { limitation_id } = await limitationsApi.create({
        limitation_type: limitType.trim(),
        category,
        description: description.trim(),
        detectability_assessment: detectability || undefined,
        assessment_method: method || undefined,
      });
      await limitationsApi.linkToVersion(limitation_id, versionId);
      return limitation_id;
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["version-limitations", versionId] });
      if (mode === "existing" && existingId) {
        qc.invalidateQueries({ queryKey: ["limitation-evidence-links", existingId] });
      }
      onDone();
    },
  });

  const canSubmit = mode === "existing"
    ? !!existingId
    : !!(limitType.trim() && description.trim());

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ marginTop: 10, padding: 12, background: "var(--surface-bg)", border: "1px solid var(--border)", borderRadius: 4 }}
    >
      {investigationId && (
        <div style={{ display: "flex", gap: 0, marginBottom: 10, border: "1px solid var(--border)", borderRadius: 4, overflow: "hidden" }}>
          {(["new", "existing"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              style={{
                flex: 1, fontSize: 11, padding: "4px 0", border: "none", cursor: "pointer",
                background: mode === m ? "var(--accent)" : "var(--surface-raised)",
                color: mode === m ? "#fff" : "var(--text-secondary)",
                fontWeight: mode === m ? 700 : 400,
              }}
            >
              {m === "new" ? "Create new" : "Link existing"}
            </button>
          ))}
        </div>
      )}

      {mode === "existing" ? (
        <label className="form-label" style={{ margin: "0 0 8px" }}>
          Investigation blind spot
          <select className="form-select" value={existingId} onChange={(e) => setExistingId(e.target.value)} required>
            <option value="">— select a blind spot —</option>
            {(invLimitations ?? []).map((l) => (
              <option key={l.id} value={l.id}>{l.limitation_type} — {l.description.slice(0, 60)}{l.description.length > 60 ? "…" : ""}</option>
            ))}
          </select>
        </label>
      ) : (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 8 }}>
            <label className="form-label" style={{ margin: 0 }}>
              Limitation type
              <input className="form-input" value={limitType} onChange={(e) => setLimitType(e.target.value)} placeholder="e.g. cloud cover, revisit period" required />
            </label>
            <label className="form-label" style={{ margin: 0 }}>
              Category
              <select className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{CAT_LABEL[c]}</option>)}
              </select>
            </label>
          </div>
          <label className="form-label" style={{ margin: "0 0 8px" }}>
            Description
            <textarea className="form-textarea" value={description} onChange={(e) => setDescription(e.target.value)} rows={2} required
              placeholder="State the capability constraint. Non-detection must not be interpreted as absence." />
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 8 }}>
            <label className="form-label" style={{ margin: 0 }}>
              Detectability assessment
              <input className="form-input" value={detectability} onChange={(e) => setDetectability(e.target.value)} placeholder="optional" />
            </label>
            <label className="form-label" style={{ margin: 0 }}>
              Assessment method
              <input className="form-input" value={method} onChange={(e) => setMethod(e.target.value)} placeholder="optional" />
            </label>
          </div>
        </>
      )}

      {mutation.error && <div className="error-box" style={{ marginBottom: 8 }}>{String(mutation.error)}</div>}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !canSubmit} style={{ fontSize: 12, padding: "5px 10px" }}>
          {mutation.isPending ? "Saving…" : mode === "existing" ? "Link to version" : "Add limitation"}
        </button>
        <button type="button" onClick={onDone} style={{ fontSize: 12, background: "none", border: "none", cursor: "pointer", color: "var(--text-secondary)" }}>cancel</button>
      </div>
    </form>
  );
}

export function VersionLimitationsPanel({ versionId, investigationId }: { versionId: string; investigationId?: string }) {
  const [open, setOpen] = useState(false);
  const [creating, setCreating] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["version-limitations", versionId],
    queryFn: () => limitationsApi.listForVersion(versionId),
    enabled: open,
  });

  return (
    <div style={{ marginTop: 6 }}>
      <button
        onClick={() => { setOpen((v) => !v); setCreating(false); }}
        style={{ fontSize: 11, background: "none", border: "none", cursor: "pointer", color: "var(--text-secondary)", padding: 0 }}
        aria-expanded={open}
      >
        {open ? "▾" : "▸"} Limitations {data?.length ? `(${data.length})` : ""}
      </button>

      {open && (
        <div style={{ marginTop: 6, paddingLeft: 10, borderLeft: "2px solid var(--border)" }}>
          {isLoading && <Spinner label="Loading…" />}

          {data?.map((l) => (
            <div key={l.limitation_id} style={{ padding: "5px 0", borderBottom: "1px solid var(--border)", fontSize: 12 }}>
              <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 2 }}>
                <span style={{ fontSize: 10, fontWeight: 700, background: "var(--surface-bg)", border: "1px solid var(--border)", borderRadius: 3, padding: "1px 5px", color: "var(--text-secondary)" }}>
                  {CAT_LABEL[l.category] ?? l.category}
                </span>
                <span style={{ fontWeight: 600 }}>{l.limitation_type}</span>
              </div>
              <p style={{ margin: 0, color: "var(--text-primary)" }}>{l.description}</p>
              {l.rationale && <p style={{ margin: "2px 0 0", fontSize: 11, color: "var(--text-secondary)", fontStyle: "italic" }}>{l.rationale}</p>}
            </div>
          ))}

          {data?.length === 0 && !creating && (
            <p style={{ fontSize: 12, color: "var(--text-muted)", margin: "4px 0" }}>No limitations linked to this version.</p>
          )}

          {creating ? (
            <CreateLimitationForm versionId={versionId} investigationId={investigationId} onDone={() => setCreating(false)} />
          ) : (
            <button
              onClick={() => setCreating(true)}
              style={{ marginTop: 8, fontSize: 11, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "2px 8px", cursor: "pointer", color: "var(--text-secondary)" }}
            >
              + Add limitation
            </button>
          )}
        </div>
      )}
    </div>
  );
}
