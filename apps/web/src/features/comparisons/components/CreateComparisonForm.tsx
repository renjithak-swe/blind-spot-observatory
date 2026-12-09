import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { comparisonsApi } from "../api";
import { evidenceApi } from "../../evidence/api";
import { investigationsApi } from "../../investigations/api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";

const PURPOSES = [
  { value: "TEMPORAL_CHANGE_DETECTION",   label: "Change over time",             hint: "Same area, different dates — looking for environmental or structural change" },
  { value: "CROSS_SENSOR_CONSISTENCY",    label: "Cross-sensor consistency",      hint: "Different sensors measuring the same variable — checking if results agree" },
  { value: "SPATIAL_RESOLUTION_EFFECT",   label: "Spatial-resolution effect",     hint: "Same sensor, different resolution — assessing scale sensitivity" },
  { value: "SPECTRAL_BAND_EQUIVALENCE",   label: "Spectral band equivalence",     hint: "Bands or indices from different sensors — checking if they measure the same thing" },
  { value: "PROCESSING_LEVEL_COMPARISON", label: "Processing-method effect",      hint: "Different processing chains, corrections or indices applied to the same imagery" },
];

const SUITABILITY = [
  { value: "DIRECT",      label: "Direct",       desc: "Directly comparable for the declared purpose without transformation." },
  { value: "TRANSFORMED", label: "Transformed",  desc: "Comparable after a documented transformation (e.g. resampling, spectral correction)." },
  { value: "CONDITIONAL", label: "Conditional",  desc: "Usable only under specific conditions or caveats — explain in rationale." },
  { value: "UNSUITABLE",  label: "Unsuitable",   desc: "Not valid for the declared purpose regardless of transformation." },
];

const DIMENSIONS: Array<{ key: string; label: string; why: string; options: string[] }> = [
  { key: "temporal_assessment",   label: "Temporal",   why: "Acquisition-time difference may introduce seasonal or event-driven changes", options: ["Compatible", "Conditional", "Incompatible", "Unknown"] },
  { key: "spatial_assessment",    label: "Spatial",    why: "Different pixel sizes, grids or projection transforms affect direct comparison", options: ["Compatible", "Transform required", "Incompatible", "Unknown"] },
  { key: "spectral_assessment",   label: "Spectral",   why: "Bands and index definitions differ across sensors and processing versions", options: ["Equivalent", "Not equivalent", "Unknown"] },
  { key: "processing_assessment", label: "Processing", why: "Scale factors, atmospheric corrections, masks and resampling vary by product", options: ["Compatible", "Different — documented", "Incompatible", "Unknown"] },
  { key: "quality_assessment",    label: "Quality",    why: "Cloud, shadow, nodata and valid-pixel coverage affect reliability of values", options: ["Adequate", "Conditional", "Inadequate", "Unknown"] },
];

interface VersionMeta {
  id: string;
  version_number: number;
  created_at: string;
  epistemic_class?: string;
}

function VersionCard({ meta, title }: { meta: VersionMeta | undefined; title: string }) {
  if (!meta) return null;
  return (
    <div style={{ marginTop: 6, padding: "8px 10px", background: "var(--surface-bg)", border: "1px solid var(--border)", borderRadius: 5, fontSize: 12 }}>
      <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 2 }}>
        <span style={{ fontFamily: "var(--font-mono)", color: "var(--text-muted)" }}>v{meta.version_number}</span>
        {meta.epistemic_class && <EpistemicBadge value={meta.epistemic_class} />}
      </div>
      <div style={{ color: "var(--text-secondary)" }}>{title}</div>
      <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 2 }}>Registered {new Date(meta.created_at).toLocaleDateString()}</div>
    </div>
  );
}

function EvidenceVersionPicker({
  label,
  investigationId,
  value,
  onChange,
}: {
  label: string;
  investigationId: string;
  value: string;
  onChange: (versionId: string, title: string, meta: VersionMeta) => void;
}) {
  const [evidenceId, setEvidenceId] = useState("");
  const [evidenceTitle, setEvidenceTitle] = useState("");

  const { data: evidenceList } = useQuery({
    queryKey: ["investigation-evidence", investigationId],
    queryFn: () => investigationsApi.evidence(investigationId),
  });

  const { data: versions } = useQuery({
    queryKey: ["evidence-versions", evidenceId],
    queryFn: () => evidenceApi.versions(evidenceId),
    enabled: !!evidenceId,
  });

  function handleEvidenceChange(id: string) {
    const ev = evidenceList?.find((e) => e.id === id);
    setEvidenceId(id);
    setEvidenceTitle(ev?.title ?? "");
    onChange("", "", {} as VersionMeta);
  }

  function handleVersionChange(vid: string) {
    const v = versions?.find((v) => v.id === vid);
    if (v) onChange(vid, evidenceTitle, v);
    else onChange("", "", {} as VersionMeta);
  }

  const selectedVersion = versions?.find((v) => v.id === value);

  return (
    <div>
      <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 6 }}>
        {label}
      </div>
      <select className="form-select" value={evidenceId} onChange={(e) => handleEvidenceChange(e.target.value)}>
        <option value="">— select evidence —</option>
        {evidenceList?.map((ev) => (
          <option key={ev.id} value={ev.id}>{ev.title}</option>
        ))}
      </select>
      {evidenceId && (
        <select className="form-select" style={{ marginTop: 6 }} value={value} onChange={(e) => handleVersionChange(e.target.value)}>
          <option value="">— select version —</option>
          {versions?.map((v) => (
            <option key={v.id} value={v.id}>v{v.version_number} · {new Date(v.created_at).toLocaleDateString()}</option>
          ))}
        </select>
      )}
      {selectedVersion && <VersionCard meta={selectedVersion} title={evidenceTitle} />}
    </div>
  );
}

function StepIndicator({ step, total }: { step: number; total: number }) {
  return (
    <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 20 }}>
      {Array.from({ length: total }, (_, i) => (
        <div key={i} style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <div style={{
            width: 24, height: 24, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center",
            fontSize: 12, fontWeight: 700,
            background: i + 1 === step ? "var(--accent)" : i + 1 < step ? "var(--accent)" : "var(--surface-raised)",
            color: i + 1 <= step ? "#fff" : "var(--text-muted)",
            border: `2px solid ${i + 1 <= step ? "var(--accent)" : "var(--border)"}`,
          }}>
            {i + 1 < step ? "✓" : i + 1}
          </div>
          {i < total - 1 && (
            <div style={{ width: 24, height: 2, background: i + 1 < step ? "var(--accent)" : "var(--border)" }} />
          )}
        </div>
      ))}
      <span style={{ marginLeft: 8, fontSize: 12, color: "var(--text-secondary)", fontWeight: 600 }}>
        {["Choose purpose", "Select observations", "Assess compatibility"][step - 1]}
      </span>
    </div>
  );
}

export function CreateComparisonForm({
  investigationId,
  onCancel,
}: {
  investigationId: string;
  onCancel: () => void;
}) {
  const qc = useQueryClient();
  const [step, setStep] = useState(1);

  // Step 1
  const [purpose, setPurpose] = useState("");

  // Step 2
  const [version1, setVersion1] = useState("");
  const [title1, setTitle1] = useState("");
  const [meta1, setMeta1] = useState<VersionMeta | null>(null);
  const [version2, setVersion2] = useState("");
  const [title2, setTitle2] = useState("");
  const [meta2, setMeta2] = useState<VersionMeta | null>(null);

  // Step 3
  const [dimRating, setDimRating] = useState<Record<string, string>>({});
  const [dimNotes, setDimNotes] = useState<Record<string, string>>({});
  const [suitability, setSuitability] = useState("");
  const [rationale, setRationale] = useState("");

  const mutation = useMutation({
    mutationFn: () => {
      function dimAssessment(key: string) {
        const r = dimRating[key];
        const n = dimNotes[key];
        if (!r && !n) return {};
        return { summary: [r, n].filter(Boolean).join(" — ") };
      }
      return comparisonsApi.create({
        investigation_id: investigationId,
        purpose,
        suitability,
        rationale: rationale.trim(),
        temporal_assessment:   dimAssessment("temporal_assessment"),
        spatial_assessment:    dimAssessment("spatial_assessment"),
        spectral_assessment:   dimAssessment("spectral_assessment"),
        processing_assessment: dimAssessment("processing_assessment"),
        quality_assessment:    dimAssessment("quality_assessment"),
        inputs: [
          { evidence_version_id: version1, input_role: "PRIMARY" },
          { evidence_version_id: version2, input_role: "SECONDARY" },
        ],
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["comparisons", investigationId] });
      onCancel();
    },
  });

  return (
    <div style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 16 }}>
        <h3 style={{ margin: 0, fontSize: 14, fontWeight: 700 }}>New comparison assessment</h3>
        <button onClick={onCancel} style={{ background: "none", border: "none", cursor: "pointer", fontSize: 18, color: "var(--text-muted)", lineHeight: 1 }}>×</button>
      </div>

      <StepIndicator step={step} total={3} />

      {/* Step 1 — Purpose */}
      {step === 1 && (
        <div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginBottom: 16 }}>
            Suitability is relative to your declared purpose — not general quality. Choose the goal that best describes this comparison.
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {PURPOSES.map((p) => (
              <label
                key={p.value}
                style={{
                  display: "flex", gap: 12, alignItems: "flex-start",
                  padding: "10px 12px", borderRadius: 6, cursor: "pointer",
                  border: `1px solid ${purpose === p.value ? "var(--accent)" : "var(--border)"}`,
                  background: purpose === p.value ? "var(--accent-light)" : "var(--surface)",
                }}
              >
                <input type="radio" name="purpose" value={p.value} checked={purpose === p.value} onChange={() => setPurpose(p.value)} style={{ marginTop: 2, flexShrink: 0 }} />
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600 }}>{p.label}</div>
                  <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>{p.hint}</div>
                </div>
              </label>
            ))}
            <label
              style={{
                display: "flex", gap: 12, alignItems: "flex-start",
                padding: "10px 12px", borderRadius: 6, cursor: "pointer",
                border: `1px solid ${purpose && !PURPOSES.find((p) => p.value === purpose) ? "var(--accent)" : "var(--border)"}`,
                background: purpose && !PURPOSES.find((p) => p.value === purpose) ? "var(--accent-light)" : "var(--surface)",
              }}
            >
              <input type="radio" name="purpose" value="__other" checked={!!purpose && !PURPOSES.find((p) => p.value === purpose)} onChange={() => setPurpose("__other")} style={{ marginTop: 2, flexShrink: 0 }} />
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 13, fontWeight: 600 }}>Other research purpose</div>
                {(!PURPOSES.find((p) => p.value === purpose) && purpose && purpose !== "__other") ? (
                  <input
                    className="form-input"
                    style={{ marginTop: 6 }}
                    value={purpose}
                    onChange={(e) => setPurpose(e.target.value)}
                    placeholder="Describe the purpose…"
                    onClick={(e) => e.stopPropagation()}
                  />
                ) : (
                  purpose === "__other" && (
                    <input
                      className="form-input"
                      style={{ marginTop: 6 }}
                      autoFocus
                      onChange={(e) => setPurpose(e.target.value)}
                      placeholder="Describe the purpose…"
                      onClick={(e) => e.stopPropagation()}
                    />
                  )
                )}
              </div>
            </label>
          </div>
          <div style={{ marginTop: 16, display: "flex", justifyContent: "flex-end" }}>
            <button className="btn-primary" disabled={!purpose || purpose === "__other"} onClick={() => setStep(2)}>
              Next: Select observations →
            </button>
          </div>
        </div>
      )}

      {/* Step 2 — Pick evidence versions */}
      {step === 2 && (
        <div>
          <div style={{ marginBottom: 12, padding: "8px 12px", background: "var(--surface-bg)", borderRadius: 5, border: "1px solid var(--border)", fontSize: 12, color: "var(--text-secondary)" }}>
            Purpose: <strong>{PURPOSES.find((p) => p.value === purpose)?.label ?? purpose}</strong>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 16 }}>
            <EvidenceVersionPicker
              label="Observation A (primary)"
              investigationId={investigationId}
              value={version1}
              onChange={(v, t, m) => { setVersion1(v); setTitle1(t); setMeta1(m?.id ? m : null); }}
            />
            <EvidenceVersionPicker
              label="Observation B (secondary)"
              investigationId={investigationId}
              value={version2}
              onChange={(v, t, m) => { setVersion2(v); setTitle2(t); setMeta2(m?.id ? m : null); }}
            />
          </div>
          {version1 && version2 && version1 === version2 && (
            <p style={{ fontSize: 12, color: "#991B1B", marginBottom: 10 }}>Select two different evidence versions.</p>
          )}
          <div style={{ display: "flex", gap: 8, justifyContent: "space-between" }}>
            <button onClick={() => setStep(1)} style={{ background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "7px 14px", cursor: "pointer", fontSize: 13, color: "var(--text-secondary)" }}>
              ← Back
            </button>
            <button className="btn-primary" disabled={!version1 || !version2 || version1 === version2} onClick={() => setStep(3)}>
              Next: Assess compatibility →
            </button>
          </div>
        </div>
      )}

      {/* Step 3 — Compatibility matrix + suitability */}
      {step === 3 && (
        <form onSubmit={(e) => { e.preventDefault(); if (suitability && rationale.trim()) mutation.mutate(); }}>
          <div style={{ marginBottom: 12, padding: "8px 12px", background: "var(--surface-bg)", borderRadius: 5, border: "1px solid var(--border)", fontSize: 12, color: "var(--text-secondary)", display: "flex", gap: 16 }}>
            <span>Purpose: <strong>{PURPOSES.find((p) => p.value === purpose)?.label ?? purpose}</strong></span>
            <span>A: <strong>{title1}</strong> v{meta1?.version_number}</span>
            <span>B: <strong>{title2}</strong> v{meta2?.version_number}</span>
          </div>

          {/* Dimension matrix */}
          <div style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 10 }}>
              Compatibility dimensions
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {DIMENSIONS.map((dim) => (
                <div key={dim.key} style={{ padding: "10px 12px", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8, marginBottom: 6 }}>
                    <div>
                      <span style={{ fontSize: 13, fontWeight: 600 }}>{dim.label}</span>
                      <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: 8 }}>{dim.why}</span>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: dimRating[dim.key] ? 8 : 0 }}>
                    {dim.options.map((opt) => (
                      <label key={opt} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, cursor: "pointer",
                        padding: "3px 10px", borderRadius: 20,
                        border: `1px solid ${dimRating[dim.key] === opt ? "var(--accent)" : "var(--border)"}`,
                        background: dimRating[dim.key] === opt ? "var(--accent-light)" : "transparent",
                        color: dimRating[dim.key] === opt ? "var(--accent)" : "var(--text-secondary)",
                        fontWeight: dimRating[dim.key] === opt ? 600 : 400,
                      }}>
                        <input
                          type="radio"
                          name={dim.key}
                          value={opt}
                          checked={dimRating[dim.key] === opt}
                          onChange={() => setDimRating((r) => ({ ...r, [dim.key]: opt }))}
                          style={{ display: "none" }}
                        />
                        {opt}
                      </label>
                    ))}
                    {dimRating[dim.key] && (
                      <button type="button" onClick={() => setDimRating((r) => { const c = { ...r }; delete c[dim.key]; return c; })}
                        style={{ fontSize: 11, color: "var(--text-muted)", background: "none", border: "none", cursor: "pointer", padding: "3px 4px" }}>
                        clear
                      </button>
                    )}
                  </div>
                  {dimRating[dim.key] && (
                    <input
                      className="form-input"
                      style={{ fontSize: 12 }}
                      placeholder={`Notes on ${dim.label.toLowerCase()} compatibility (optional)`}
                      value={dimNotes[dim.key] ?? ""}
                      onChange={(e) => setDimNotes((n) => ({ ...n, [dim.key]: e.target.value }))}
                    />
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Suitability */}
          <div style={{ marginBottom: 14 }}>
            <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>
              Overall compatibility classification <span style={{ color: "#991B1B" }}>*</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {SUITABILITY.map((s) => (
                <label
                  key={s.value}
                  style={{
                    display: "flex", gap: 10, alignItems: "flex-start", padding: "9px 12px", borderRadius: 6, cursor: "pointer",
                    border: `1px solid ${suitability === s.value ? "var(--accent)" : "var(--border)"}`,
                    background: suitability === s.value ? "var(--accent-light)" : "var(--surface)",
                  }}
                >
                  <input type="radio" name="suitability" value={s.value} checked={suitability === s.value} onChange={() => setSuitability(s.value)} style={{ marginTop: 2, flexShrink: 0 }} />
                  <div>
                    <div style={{ fontSize: 13, fontWeight: 600 }}>{s.label}</div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 1 }}>{s.desc}</div>
                  </div>
                </label>
              ))}
            </div>
          </div>

          {/* Rationale */}
          <label className="form-label" style={{ marginBottom: 14 }}>
            Rationale <span style={{ color: "#991B1B" }}>*</span>
            <textarea
              className="form-textarea"
              value={rationale}
              onChange={(e) => setRationale(e.target.value)}
              rows={3}
              required
              placeholder="Explain the classification. What conditions, caveats or limitations apply? For CONDITIONAL or UNSUITABLE, state which dimension drove the decision."
            />
          </label>

          {mutation.error && (
            <div className="error-box" style={{ marginBottom: 10 }}>{String(mutation.error)}</div>
          )}

          <div style={{ display: "flex", gap: 8, justifyContent: "space-between" }}>
            <button type="button" onClick={() => setStep(2)} style={{ background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "7px 14px", cursor: "pointer", fontSize: 13, color: "var(--text-secondary)" }}>
              ← Back
            </button>
            <button type="submit" className="btn-primary" disabled={mutation.isPending || !suitability || !rationale.trim()}>
              {mutation.isPending ? "Saving…" : "Save assessment"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
