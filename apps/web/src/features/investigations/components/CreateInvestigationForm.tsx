import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { investigationsApi } from "../api";
import { AoiPicker, type AoiSelection } from "../../../shared/map/AoiPicker";

function toSlug(title: string): string {
  return title.toLowerCase().trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
}

export function CreateInvestigationForm({ onCancel }: { onCancel: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [step, setStep] = useState<1 | 2>(1);

  // Step 1
  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [slugManual, setSlugManual] = useState(false);
  const [question, setQuestion] = useState("");

  // Step 2 (AOI — optional)
  const [aoi, setAoi] = useState<AoiSelection | null>(null);
  const [createdId, setCreatedId] = useState<string | null>(null);

  function handleTitleChange(v: string) {
    setTitle(v);
    if (!slugManual) setSlug(toSlug(v));
  }

  const createMutation = useMutation({
    mutationFn: (asDraft: boolean) =>
      investigationsApi.create({
        title: title.trim(),
        slug: slug.trim(),
        questions: question.trim() ? [question.trim()] : [],
        status: asDraft ? "DRAFT" : "ACTIVE",
      }),
    onSuccess: (data, asDraft) => {
      qc.invalidateQueries({ queryKey: ["investigations"] });
      if (asDraft) {
        // Stay in form for step 2 — set AOI before navigating
        setCreatedId(data.investigation_id);
        setStep(2);
      } else {
        navigate(`/investigations/${data.investigation_id}`);
      }
    },
  });

  const aoiMutation = useMutation({
    mutationFn: () =>
      aoi && createdId
        ? investigationsApi.setAoi(createdId, aoi.name, aoi.geojson)
        : Promise.resolve(null),
    onSuccess: () => {
      navigate(`/investigations/${createdId}`);
    },
  });

  function handleDraftAndContinue(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !slug.trim()) return;
    createMutation.mutate(true);
  }

  function handleCreateActive(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !slug.trim()) return;
    createMutation.mutate(false);
  }

  function handleStep2Finish() {
    if (aoi && createdId) {
      aoiMutation.mutate();
    } else {
      navigate(`/investigations/${createdId}`);
    }
  }

  return (
    <div style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}>
      {/* Step indicators */}
      <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 18 }}>
        {[1, 2].map((s) => (
          <div key={s} style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <div style={{
              width: 22, height: 22, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 11, fontWeight: 700,
              background: s === step ? "var(--accent)" : s < step ? "var(--accent)" : "var(--surface-raised)",
              color: s <= step ? "#fff" : "var(--text-muted)",
              border: `2px solid ${s <= step ? "var(--accent)" : "var(--border)"}`,
            }}>
              {s < step ? "✓" : s}
            </div>
            {s < 2 && <div style={{ width: 20, height: 2, background: s < step ? "var(--accent)" : "var(--border)" }} />}
          </div>
        ))}
        <span style={{ marginLeft: 8, fontSize: 12, color: "var(--text-secondary)", fontWeight: 600 }}>
          {step === 1 ? "Investigation details" : "Area of interest (optional)"}
        </span>
      </div>

      {step === 1 && (
        <form>
          <h2 style={{ margin: "0 0 16px", fontSize: 15, fontWeight: 700 }}>New investigation</h2>

          <label className="form-label" style={{ marginBottom: 12 }}>
            Title
            <input
              className="form-input"
              value={title}
              onChange={(e) => handleTitleChange(e.target.value)}
              placeholder="e.g. Bellandur Lake — Vegetation Observation Study"
              required
              autoFocus
            />
          </label>

          <label className="form-label" style={{ marginBottom: 12 }}>
            Slug
            <input
              className="form-input"
              value={slug}
              onChange={(e) => { setSlug(e.target.value); setSlugManual(true); }}
              placeholder="auto-generated from title"
              pattern="[a-z0-9][a-z0-9\-]*"
              title="Lowercase letters, numbers and hyphens only"
              required
              style={{ fontFamily: "var(--font-mono)", fontSize: 12 }}
            />
            <span style={{ fontSize: 11, color: "var(--text-muted)", fontWeight: 400, textTransform: "none", letterSpacing: 0 }}>
              Auto-derived from title — edit to override.
            </span>
          </label>

          <label className="form-label" style={{ marginBottom: 16 }}>
            Research question
            <textarea
              className="form-textarea"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              rows={3}
              placeholder="What motivates this investigation? Not a hypothesis."
            />
          </label>

          {createMutation.error && (
            <div className="error-box" style={{ marginBottom: 12 }}>{String(createMutation.error)}</div>
          )}

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn-primary"
              disabled={createMutation.isPending || !title.trim() || !slug.trim()}
              onClick={handleDraftAndContinue}
            >
              {createMutation.isPending ? "Saving…" : "Next: set area →"}
            </button>
            <button
              type="button"
              className="btn-primary"
              disabled={createMutation.isPending || !title.trim() || !slug.trim()}
              onClick={handleCreateActive}
              style={{ background: "var(--surface-raised)", color: "var(--text-primary)", border: "1px solid var(--border)" }}
            >
              Create without area
            </button>
            <button
              type="button"
              onClick={onCancel}
              style={{ padding: "7px 14px", fontSize: 13, background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {step === 2 && (
        <div>
          <h2 style={{ margin: "0 0 6px", fontSize: 15, fontWeight: 700 }}>Area of interest</h2>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", margin: "0 0 14px", lineHeight: 1.5 }}>
            Define the geographic area this investigation covers. Search by place name — the matching region is used as the AOI. You can skip this and define the area later via the Discovery tab.
          </p>

          <AoiPicker value={aoi} onChange={setAoi} />

          {aoiMutation.error && (
            <div className="error-box" style={{ marginTop: 10 }}>{String(aoiMutation.error)}</div>
          )}

          <div style={{ display: "flex", gap: 8, marginTop: 16 }}>
            <button
              type="button"
              className="btn-primary"
              onClick={handleStep2Finish}
              disabled={aoiMutation.isPending}
            >
              {aoiMutation.isPending ? "Saving…" : aoi ? "Save area and open →" : "Skip — open investigation →"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
