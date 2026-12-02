import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { limitationsApi, type LimitationSummary, type EvidenceLinkSummary } from "../api";
import { proposalsApi } from "../../proposals/api";
import { ProposalForm } from "../../proposals/components/ProposalForm";
import { Spinner } from "../../../shared/components/Spinner";
import { InvestigationMap } from "../../../shared/map/InvestigationMap";

const CATEGORIES = [
  "OBSERVATION_AVAILABILITY",
  "DETECTION_CAPABILITY",
  "INTERPRETATION_CAPABILITY",
  "PROCESSING",
  "GOVERNANCE",
];

const CAT_LABEL: Record<string, string> = {
  OBSERVATION_AVAILABILITY: "Observation availability",
  DETECTION_CAPABILITY:     "Detection capability",
  INTERPRETATION_CAPABILITY:"Interpretation capability",
  PROCESSING:               "Processing",
  GOVERNANCE:               "Governance",
};

const CAT_COLOR: Record<string, React.CSSProperties> = {
  OBSERVATION_AVAILABILITY: { color: "#7E22CE", background: "#FAF5FF", border: "1px solid #E9D5FF" },
  DETECTION_CAPABILITY:     { color: "#92400E", background: "#FEF3C7", border: "1px solid #FDE68A" },
  INTERPRETATION_CAPABILITY:{ color: "#1D4ED8", background: "#EFF6FF", border: "1px solid #BFDBFE" },
  PROCESSING:               { color: "#374151", background: "#F3F4F6", border: "1px solid #E5E7EB" },
  GOVERNANCE:               { color: "#991B1B", background: "#FEF2F2", border: "1px solid #FECACA" },
};

function catPill(category: string) {
  return {
    ...(CAT_COLOR[category] ?? {}),
    fontSize: 11,
    fontWeight: 700,
    padding: "2px 7px",
    borderRadius: 4,
    display: "inline-block",
  };
}

function DetailPanel({
  lim,
  investigationId,
}: {
  lim: LimitationSummary;
  investigationId: string;
}) {
  const [proposing, setProposing] = useState(false);
  const qc = useQueryClient();

  const { data: proposals } = useQuery({
    queryKey: ["proposals", investigationId],
    queryFn: () => proposalsApi.list(investigationId),
  });

  const { data: linkedEvidence } = useQuery({
    queryKey: ["limitation-evidence-links", lim.id],
    queryFn: () => limitationsApi.linkedEvidence(lim.id),
  });

  const linkedProposals = (proposals ?? []).filter((p) => p.originating_limitation_id === lim.id);

  return (
    <div style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8, padding: 16 }}>
      <div style={{ display: "flex", gap: 8, alignItems: "flex-start", marginBottom: 10, flexWrap: "wrap" }}>
        <span style={catPill(lim.category)}>{CAT_LABEL[lim.category] ?? lim.category}</span>
        <span style={{ fontWeight: 700, fontSize: 15 }}>{lim.limitation_type}</span>
      </div>

      <p style={{ margin: "0 0 12px", fontSize: 13, lineHeight: 1.5 }}>{lim.description}</p>

      {(lim.detectability_assessment || lim.assessment_method || lim.temporal_start || lim.temporal_end) && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 12 }}>
          {lim.detectability_assessment && (
            <div>
              <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 2 }}>Detectability</div>
              <div style={{ fontSize: 12 }}>{lim.detectability_assessment}</div>
            </div>
          )}
          {lim.assessment_method && (
            <div>
              <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 2 }}>Method</div>
              <div style={{ fontSize: 12 }}>{lim.assessment_method}</div>
            </div>
          )}
          {(lim.temporal_start || lim.temporal_end) && (
            <div style={{ gridColumn: "1 / -1" }}>
              <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 2 }}>Temporal scope</div>
              <div style={{ fontSize: 12, fontFamily: "var(--font-mono)" }}>
                {lim.temporal_start ? new Date(lim.temporal_start).toLocaleDateString() : "open"}
                {" – "}
                {lim.temporal_end ? new Date(lim.temporal_end).toLocaleDateString() : "present"}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Origin / provenance */}
      {lim.origin_source && (
        <div style={{ marginBottom: 12, padding: "7px 10px", background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)", fontSize: 12, color: "var(--text-secondary)" }}>
          <span style={{ fontWeight: 600, fontSize: 11, textTransform: "uppercase", letterSpacing: "0.07em" }}>Source</span>
          <span style={{ marginLeft: 8 }}>{lim.origin_source}</span>
        </div>
      )}

      {/* Affected area mini-map */}
      {lim.affected_area_geojson && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 6 }}>Affected area</div>
          <InvestigationMap aoiGeojson={lim.affected_area_geojson} interactive={false} height={160} />
        </div>
      )}

      {/* Affected evidence versions */}
      {(linkedEvidence?.length ?? 0) > 0 && (
        <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12, marginBottom: 12 }}>
          <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>
            Affected evidence ({linkedEvidence!.length})
          </div>
          {(linkedEvidence as EvidenceLinkSummary[]).map((ev) => (
            <div key={ev.evidence_version_id} style={{ fontSize: 12, padding: "5px 8px", background: "var(--surface-raised)", borderRadius: 4, marginBottom: 3, border: "1px solid var(--border)", display: "flex", gap: 8, alignItems: "baseline" }}>
              <span style={{ fontWeight: 600 }}>{ev.evidence_title}</span>
              <span style={{ color: "var(--text-muted)", fontFamily: "var(--font-mono)", fontSize: 11 }}>v{ev.version_number}</span>
              {ev.rationale && <span style={{ color: "var(--text-secondary)", fontStyle: "italic" }}>— {ev.rationale}</span>}
            </div>
          ))}
        </div>
      )}

      {/* Linked proposals */}
      <div style={{ borderTop: "1px solid var(--border)", paddingTop: 12, marginTop: 4 }}>
        <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>
          Observation proposals ({linkedProposals.length})
        </div>

        {linkedProposals.length > 0 && (
          <div style={{ marginBottom: 10 }}>
            {linkedProposals.map((p) => (
              <div key={p.id} style={{ fontSize: 12, padding: "6px 8px", background: "var(--surface-raised)", borderRadius: 4, marginBottom: 4, border: "1px solid var(--border)" }}>
                <span className={`badge badge-status-${p.status.toLowerCase().replace(/_/g, "-")}`} style={{ fontSize: 10, marginRight: 6 }}>{p.status}</span>
                {p.question}
              </div>
            ))}
          </div>
        )}

        {!proposing ? (
          <button
            type="button"
            onClick={() => setProposing(true)}
            style={{ fontSize: 12, padding: "5px 10px", background: "none", border: "1px solid #7C3AED", borderRadius: 4, cursor: "pointer", color: "#7C3AED" }}
          >
            → Propose observation
          </button>
        ) : (
          <ProposalForm
            investigationId={investigationId}
            originatingLimitationId={lim.id}
            onCreated={() => {
              qc.invalidateQueries({ queryKey: ["proposals", investigationId] });
              setProposing(false);
            }}
            onCancel={() => setProposing(false)}
          />
        )}
      </div>

      <div style={{ marginTop: 10, fontSize: 10, color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
        Recorded {new Date(lim.created_at).toLocaleDateString()}
        {" · "}
        <span style={{ opacity: 0.6 }}>See Observations tab for version-specific limitations</span>
      </div>
    </div>
  );
}

function CreateLimitationForm({
  investigationId,
  onDone,
}: {
  investigationId: string;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [limitType, setLimitType] = useState("");
  const [category, setCategory] = useState("OBSERVATION_AVAILABILITY");
  const [description, setDescription] = useState("");
  const [detectability, setDetectability] = useState("");
  const [method, setMethod] = useState("");
  const [temporalStart, setTemporalStart] = useState("");
  const [temporalEnd, setTemporalEnd] = useState("");
  const [originSource, setOriginSource] = useState("");

  const mutation = useMutation({
    mutationFn: () =>
      limitationsApi.create({
        limitation_type: limitType.trim(),
        category,
        description: description.trim(),
        investigation_id: investigationId,
        detectability_assessment: detectability || undefined,
        assessment_method: method || undefined,
        temporal_start: temporalStart || undefined,
        temporal_end: temporalEnd || undefined,
        origin_source: originSource.trim() || undefined,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investigation-limitations", investigationId] });
      onDone();
    },
  });

  const canSubmit = limitType.trim() && description.trim();

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}
    >
      <h3 style={{ margin: "0 0 14px", fontSize: 14, fontWeight: 700 }}>Record limitation or blind spot</h3>

      <div style={{ marginBottom: 12, padding: 10, fontSize: 12, color: "var(--text-secondary)", background: "var(--surface-bg)", borderRadius: 4, border: "1px solid var(--border)" }}>
        A blind spot is an area of the investigation space where reliable evidence is structurally unavailable.
        Non-detection must not be interpreted as absence. Unknown values must remain unknown.
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Limitation type
          <input className="form-input" value={limitType} onChange={(e) => setLimitType(e.target.value)}
            placeholder="e.g. cloud cover, sensor resolution, revisit gap" required autoFocus />
        </label>
        <label className="form-label" style={{ margin: 0 }}>
          Category
          <select className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{CAT_LABEL[c]}</option>)}
          </select>
        </label>
      </div>

      <label className="form-label" style={{ margin: "0 0 10px" }}>
        Description
        <textarea className="form-textarea" value={description} onChange={(e) => setDescription(e.target.value)} rows={3} required
          placeholder="Describe the limitation. Explain what cannot be observed, detected or interpreted, and why. Non-detection is not absence." />
      </label>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Detectability assessment
          <input className="form-input" value={detectability} onChange={(e) => setDetectability(e.target.value)} placeholder="optional" />
        </label>
        <label className="form-label" style={{ margin: 0 }}>
          Assessment method
          <input className="form-input" value={method} onChange={(e) => setMethod(e.target.value)} placeholder="optional" />
        </label>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Temporal start
          <input className="form-input" type="date" value={temporalStart} onChange={(e) => setTemporalStart(e.target.value)} />
        </label>
        <label className="form-label" style={{ margin: 0 }}>
          Temporal end
          <input className="form-input" type="date" value={temporalEnd} onChange={(e) => setTemporalEnd(e.target.value)} />
        </label>
      </div>

      <label className="form-label" style={{ margin: "0 0 10px" }}>
        Origin / source
        <input className="form-input" value={originSource} onChange={(e) => setOriginSource(e.target.value)}
          placeholder="Where does this limitation come from? e.g. Sensor spec sheet, field survey, literature" />
      </label>

      {mutation.error && <div className="error-box" style={{ marginBottom: 10 }}>{String(mutation.error)}</div>}

      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !canSubmit}>
          {mutation.isPending ? "Saving…" : "Save limitation"}
        </button>
        <button type="button" onClick={onDone} style={{ padding: "7px 14px", fontSize: 13, background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function LimitationsPanel({ investigationId }: { investigationId: string }) {
  const [creating, setCreating] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [filterCat, setFilterCat] = useState<string>("ALL");
  const [filterAddressed, setFilterAddressed] = useState<"all" | "addressed" | "unaddressed">("all");

  const { data, isLoading, error } = useQuery({
    queryKey: ["investigation-limitations", investigationId],
    queryFn: () => limitationsApi.listForInvestigation(investigationId),
  });

  const { data: proposals } = useQuery({
    queryKey: ["proposals", investigationId],
    queryFn: () => proposalsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading limitations…" />;
  if (error) return <div className="error-box">{String(error)}</div>;

  const proposalCounts: Record<string, number> = {};
  for (const p of proposals ?? []) {
    if (p.originating_limitation_id) {
      proposalCounts[p.originating_limitation_id] = (proposalCounts[p.originating_limitation_id] ?? 0) + 1;
    }
  }

  const filteredData = (data ?? []).filter((l) => {
    if (filterCat !== "ALL" && l.category !== filterCat) return false;
    if (filterAddressed === "addressed" && !proposalCounts[l.id]) return false;
    if (filterAddressed === "unaddressed" && proposalCounts[l.id]) return false;
    return true;
  });

  const selected = filteredData.find((l) => l.id === selectedId) ?? null;
  const byCategory = (cat: string) => filteredData.filter((l) => l.category === cat);

  return (
    <div>
      {creating ? (
        <CreateLimitationForm investigationId={investigationId} onDone={() => setCreating(false)} />
      ) : (
        <div style={{ marginBottom: 16, display: "flex", alignItems: "center", gap: 12 }}>
          <button className="btn-primary" onClick={() => setCreating(true)}>+ Record limitation</button>
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
            Non-detection ≠ absence.
          </span>
        </div>
      )}

      {!data?.length && !creating && (
        <div className="empty-state">
          <p>No limitations or blind spots recorded for this investigation yet.</p>
          <p style={{ marginTop: 8, fontSize: 12 }}>
            Record a limitation to begin the blind spot journey: limitation → propose alternative observation.
          </p>
        </div>
      )}

      {!creating && !!data?.length && (
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center", marginBottom: 14 }}>
          {/* Category filter */}
          {(["ALL", ...CATEGORIES] as string[]).map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => { setFilterCat(cat); setSelectedId(null); }}
              style={{
                fontSize: 11, fontWeight: 600, padding: "3px 10px", borderRadius: 20,
                border: `1px solid ${filterCat === cat ? "var(--accent)" : "var(--border)"}`,
                background: filterCat === cat ? "var(--accent)" : "var(--surface-raised)",
                color: filterCat === cat ? "#fff" : "var(--text-secondary)",
                cursor: "pointer",
              }}
            >
              {cat === "ALL" ? "All" : (CAT_LABEL[cat] ?? cat)}
            </button>
          ))}
          <span style={{ width: 1, height: 18, background: "var(--border)", flexShrink: 0 }} />
          {/* Addressed filter */}
          {(["all", "unaddressed", "addressed"] as const).map((f) => (
            <button
              key={f}
              type="button"
              onClick={() => { setFilterAddressed(f); setSelectedId(null); }}
              style={{
                fontSize: 11, padding: "3px 10px", borderRadius: 20,
                border: `1px solid ${filterAddressed === f ? "var(--accent)" : "var(--border)"}`,
                background: filterAddressed === f ? "var(--accent-light)" : "transparent",
                color: filterAddressed === f ? "var(--accent)" : "var(--text-secondary)",
                fontWeight: filterAddressed === f ? 600 : 400,
                cursor: "pointer",
              }}
            >
              {f === "all" ? "All" : f === "unaddressed" ? "No proposal" : "Has proposal"}
            </button>
          ))}
          {filteredData.length !== data.length && (
            <span style={{ fontSize: 11, color: "var(--text-muted)", marginLeft: 4 }}>
              {filteredData.length} of {data.length}
            </span>
          )}
        </div>
      )}

      {!creating && !!data?.length && filteredData.length === 0 && (
        <div style={{ padding: "16px", textAlign: "center", color: "var(--text-muted)", fontSize: 13 }}>
          No limitations match the selected filters.
        </div>
      )}

      {!creating && !!filteredData.length && (
        <div style={{ display: "grid", gridTemplateColumns: "clamp(220px, 30%, 300px) 1fr", gap: 16, alignItems: "start" }}>
          {/* Left: compact list */}
          <div>
            {CATEGORIES.map((cat) => {
              const items = byCategory(cat);
              if (!items.length) return null;
              return (
                <div key={cat} style={{ marginBottom: 14 }}>
                  <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 5 }}>
                    {CAT_LABEL[cat]}
                  </div>
                  {items.map((lim: LimitationSummary) => (
                    <button
                      key={lim.id}
                      type="button"
                      onClick={() => setSelectedId(lim.id === selectedId ? null : lim.id)}
                      style={{
                        display: "block", width: "100%", textAlign: "left",
                        padding: "8px 10px", borderRadius: 5, marginBottom: 3,
                        background: selectedId === lim.id ? "var(--accent-light)" : "var(--surface)",
                        border: `1px solid ${selectedId === lim.id ? "var(--accent)" : "var(--border)"}`,
                        cursor: "pointer",
                      }}
                    >
                      <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 2 }}>{lim.limitation_type}</div>
                      <div style={{
                        fontSize: 11, color: "var(--text-secondary)",
                        display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden",
                      }}>
                        {lim.description}
                      </div>
                      {/* Temporal range bar */}
                      {(lim.temporal_start || lim.temporal_end) && (
                        <div style={{ marginTop: 5, display: "flex", alignItems: "center", gap: 4 }}>
                          <span style={{ fontSize: 9, color: "var(--text-muted)", fontFamily: "var(--font-mono)", whiteSpace: "nowrap" }}>
                            {lim.temporal_start ? new Date(lim.temporal_start).getFullYear() : "open"}
                          </span>
                          <div style={{ flex: 1, height: 3, background: "var(--border)", borderRadius: 2, position: "relative" }}>
                            <div style={{ position: "absolute", inset: "0 0 0 0", background: "var(--accent)", borderRadius: 2, opacity: 0.5 }} />
                          </div>
                          <span style={{ fontSize: 9, color: "var(--text-muted)", fontFamily: "var(--font-mono)", whiteSpace: "nowrap" }}>
                            {lim.temporal_end ? new Date(lim.temporal_end).getFullYear() : "now"}
                          </span>
                        </div>
                      )}
                      <div style={{ display: "flex", gap: 6, marginTop: 3, flexWrap: "wrap" }}>
                        {proposalCounts[lim.id] > 0 && (
                          <span style={{ fontSize: 10, color: "#7C3AED" }}>
                            {proposalCounts[lim.id]} proposal{proposalCounts[lim.id] !== 1 ? "s" : ""}
                          </span>
                        )}
                        {lim.affected_area_geojson && (
                          <span style={{ fontSize: 10, color: "var(--text-muted)" }}>📍 spatial</span>
                        )}
                        {lim.origin_source && (
                          <span style={{ fontSize: 10, color: "var(--text-muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 100 }}>
                            {lim.origin_source}
                          </span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
              );
            })}
          </div>

          {/* Right: detail panel */}
          {selected ? (
            <DetailPanel
              key={selected.id}
              lim={selected}
              investigationId={investigationId}
            />
          ) : (
            <div style={{ padding: "24px 16px", textAlign: "center", color: "var(--text-muted)", fontSize: 13, background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8 }}>
              Select a limitation to see its detail and linked proposals
            </div>
          )}
        </div>
      )}
    </div>
  );
}
