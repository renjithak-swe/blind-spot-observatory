import { useState } from "react";
import { Link, useParams, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { investigationsApi, type AlternativeQuestion } from "../api";
import { AoiPicker, type AoiSelection } from "../../../shared/map/AoiPicker";
import { InvestigationOverview } from "../components/InvestigationOverview";
import { EvidenceList } from "../../evidence/components/EvidenceList";
import { EvidenceTimeline } from "../../evidence/components/EvidenceTimeline";
import { ClaimList } from "../../claims/components/ClaimList";
import { Spinner } from "../../../shared/components/Spinner";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";
import { DiscoveryPanel } from "../../discovery/components/DiscoveryPanel";
import { ContributionList } from "../../contributions/components/ContributionList";
import { ContributionForm } from "../../contributions/components/ContributionForm";
import { ProposalList } from "../../proposals/components/ProposalList";
import { ProposalForm } from "../../proposals/components/ProposalForm";
import { ComparisonMapView } from "../../processing/components/ComparisonMapView";
import { ProcessingPanel } from "../../processing/components/ProcessingPanel";
import { LimitationsPanel } from "../../limitations/components/LimitationsPanel";
import { MissingMap } from "../../missingness/MissingMap";
import { TemporalAvailability } from "../../missingness/TemporalAvailability";
import { AnnotationPanel } from "../../annotations/components/AnnotationPanel";
import { ComparisonStudio } from "../components/ComparisonStudio";

const TABS = ["overview", "observations", "discover", "compare", "blind-spots", "interpretations", "observe-next", "governance", "map"] as const;
type Tab = typeof TABS[number];


function ObservationsContent({
  evidence,
  investigationId,
  onDiscover,
}: {
  evidence: import("../api").EvidenceSummary[] | undefined;
  investigationId: string;
  onDiscover: () => void;
}) {
  const [view, setView] = useState<"list" | "sources">("list");
  return (
    <>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 16 }}>
        <div className="page-header" style={{ marginBottom: 0 }}>
          <h2 style={{ fontSize: 16 }}>Observations</h2>
          <p>Source observations, derived products and their sensor characteristics. Epistemic class is recorded per evidence item — it is independent of review state.</p>
        </div>
        <div style={{ display: "flex", gap: 2, border: "1px solid var(--border)", borderRadius: 6, padding: 2, flexShrink: 0 }}>
          {(["list", "sources"] as const).map(v => (
            <button
              key={v}
              onClick={() => setView(v)}
              style={{
                padding: "4px 10px", fontSize: 12, borderRadius: 4, border: "none",
                background: view === v ? "var(--accent)" : "transparent",
                color: view === v ? "#fff" : "var(--text-secondary)",
                cursor: "pointer", fontWeight: view === v ? 600 : 400,
              }}
            >
              {v === "list" ? "List" : "By source type"}
            </button>
          ))}
        </div>
      </div>
      {!evidence ? (
        <Spinner />
      ) : view === "list" ? (
        <EvidenceList items={evidence} onDiscover={onDiscover} investigationId={investigationId} />
      ) : (
        <EvidenceTimeline items={evidence} onDiscover={onDiscover} investigationId={investigationId} />
      )}
    </>
  );
}

function statusClass(s: string) {
  return `badge badge-status-${s.toLowerCase()}`;
}

function AoiSetInline({ investigationId, onDone }: { investigationId: string; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [aoi, setAoi] = useState<AoiSelection | null>(null);
  const mutation = useMutation({
    mutationFn: () => investigationsApi.setAoi(investigationId, aoi!.name, aoi!.geojson),
    onSuccess: () => { onDone(); setOpen(false); },
  });

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        style={{ fontSize: 12, color: "var(--accent)", background: "none", border: "none", cursor: "pointer", padding: 0, fontWeight: 600 }}
      >
        + Set area of interest
      </button>
    );
  }
  return (
    <div style={{ marginTop: 8, padding: "12px 14px", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 6 }}>
      <AoiPicker value={aoi} onChange={setAoi} />
      <div style={{ marginTop: 10, display: "flex", gap: 8 }}>
        <button className="btn-primary" disabled={!aoi || mutation.isPending} onClick={() => mutation.mutate()}>
          {mutation.isPending ? "Saving…" : "Save area"}
        </button>
        <button onClick={() => setOpen(false)} style={{ background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "7px 12px", cursor: "pointer", fontSize: 13, color: "var(--text-secondary)" }}>
          Cancel
        </button>
      </div>
    </div>
  );
}

export function InvestigationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const qc = useQueryClient();
  // ?tab= is untrusted: only a known tab name is used (deep link from Screen 03; never geometry, T31).
  const requested = useSearchParams()[0].get("tab");
  const [tab, setTab] = useState<Tab>(TABS.find((t) => t === requested) ?? "overview");
  const [confirmDelete, setConfirmDelete] = useState(false);

  const { data: inv, isLoading, error } = useQuery({
    queryKey: ["investigation", id],
    queryFn: () => investigationsApi.get(id!),
    enabled: !!id,
  });

  const { data: evidence } = useQuery({
    queryKey: ["investigation-evidence", id],
    queryFn: () => investigationsApi.evidence(id!),
    enabled: !!id,
  });

  const { data: questionsData } = useQuery({
    queryKey: ["investigation-questions", id],
    queryFn: () => investigationsApi.questions(id!),
    enabled: !!id,
  });

  const deleteMutation = useMutation({
    mutationFn: () => investigationsApi.delete(id!),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investigations"] });
      navigate("/investigations");
    },
  });

  const activateMutation = useMutation({
    mutationFn: () => investigationsApi.updateStatus(id!, "ACTIVE"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investigation", id] }),
  });

  if (isLoading) return <div style={{ padding: 32 }}><Spinner label="Loading investigation…" /></div>;
  if (error) return <div style={{ padding: 32 }}><ErrorMessage error={error} /></div>;
  if (!inv) return null;

  const primaryQuestion = inv.questions[0];

  return (
    <div>
      {/* Header */}
      <div className="inv-header">
        <div style={{ marginBottom: 8, display: "flex", gap: 12, alignItems: "center" }}>
          <Link to="/map" style={{ fontSize: 12, color: "var(--text-secondary)" }}>← Explore</Link>
          <span style={{ color: "var(--border)", fontSize: 12 }}>·</span>
          <Link to="/investigations" style={{ fontSize: 12, color: "var(--text-secondary)" }}>Investigations</Link>
        </div>
        <div className="inv-header-top">
          <h1 style={{ fontFamily: "var(--font-editorial)", fontWeight: 700, letterSpacing: "-0.01em" }}>{inv.title}</h1>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexShrink: 0 }}>
            <span className={statusClass(inv.status)}>{inv.status}</span>
            {inv.status === "DRAFT" && (
              <button
                onClick={() => activateMutation.mutate()}
                disabled={activateMutation.isPending}
                style={{ fontSize: 12, padding: "3px 10px", borderRadius: 4, border: "1px solid #166534", background: "#F0FDF4", color: "#166534", cursor: "pointer", fontWeight: 600 }}
              >
                {activateMutation.isPending ? "…" : "Activate"}
              </button>
            )}
            {!confirmDelete ? (
              <button
                onClick={() => setConfirmDelete(true)}
                style={{ fontSize: 12, padding: "3px 10px", borderRadius: 4, border: "1px solid var(--border)", background: "none", color: "var(--text-secondary)", cursor: "pointer" }}
              >
                Delete
              </button>
            ) : (
              <span style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <span style={{ fontSize: 12, color: "#991B1B" }}>Archive this investigation?</span>
                <button
                  onClick={() => deleteMutation.mutate()}
                  disabled={deleteMutation.isPending}
                  style={{ fontSize: 12, padding: "3px 10px", borderRadius: 4, border: "none", background: "#991B1B", color: "#fff", cursor: "pointer", fontWeight: 600 }}
                >
                  {deleteMutation.isPending ? "…" : "Yes, archive"}
                </button>
                <button
                  onClick={() => setConfirmDelete(false)}
                  style={{ fontSize: 12, padding: "3px 8px", borderRadius: 4, border: "1px solid var(--border)", background: "none", color: "var(--text-secondary)", cursor: "pointer" }}
                >
                  Cancel
                </button>
              </span>
            )}
          </div>
        </div>
        <div style={{ fontSize: 12, color: "var(--text-muted)", fontFamily: "var(--font-mono)", marginTop: 2 }}>{inv.slug}</div>
        {primaryQuestion && (
          <div className="inv-question">
            <strong style={{ display: "block", fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 4, fontStyle: "normal" }}>Research question</strong>
            {primaryQuestion.question_text}
          </div>
        )}
        {questionsData?.alternatives && questionsData.alternatives.length > 0 && (
          <details style={{ marginTop: 8 }}>
            <summary style={{ cursor: "pointer", fontSize: 12, fontWeight: 600, color: "var(--text-secondary)", userSelect: "none" }}>
              Alternative questions ({questionsData.alternatives.length})
            </summary>
            <div style={{ marginTop: 8, paddingLeft: 12, borderLeft: "2px solid var(--border)" }}>
              {questionsData.alternatives.map((alt: AlternativeQuestion) => (
                <div key={alt.contribution_id} style={{ marginBottom: 10 }}>
                  <div style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 4 }}>
                    <span className="badge" style={{ fontSize: 10, padding: "2px 6px" }}>{alt.epistemic_class}</span>
                    <span className={`badge badge-status-${alt.review_state.toLowerCase().replace(/_/g, "-")}`} style={{ fontSize: 10, padding: "2px 6px" }}>
                      {alt.review_state}
                    </span>
                  </div>
                  <p style={{ margin: 0, fontSize: 13, fontStyle: "italic", color: "var(--text-primary)" }}>
                    {alt.alternative_question}
                  </p>
                  {alt.rationale && (
                    <p style={{ margin: "4px 0 0", fontSize: 12, color: "var(--text-secondary)" }}>{alt.rationale}</p>
                  )}
                </div>
              ))}
            </div>
          </details>
        )}
        {inv.aoi ? (
          <div style={{ marginTop: 8, fontSize: 12, color: "var(--text-secondary)" }}>
            AOI v{inv.aoi.version_number}
            {inv.aoi.geometry_type && ` · ${inv.aoi.geometry_type}`}
          </div>
        ) : (
          <div style={{ marginTop: 8 }}>
            <AoiSetInline investigationId={inv.id} onDone={() => qc.invalidateQueries({ queryKey: ["investigation", id] })} />
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="inv-tabs-wrap">
        <div className="tabs">
          {([
            ["overview",        "Overview"],
            ["observations",    `Observations${evidence ? ` (${evidence.length})` : ""}`],
            ["blind-spots",     "Blind Spots"],
            ["compare",         "Compare"],
            ["interpretations", "Perspectives"],
            ["observe-next",    "Observe Next"],
            ["governance",      "Governance"],
            ["map",             "Map"],
          ] as [Tab, string][]).map(([t, label]) => (
            <button
              key={t}
              className={`tab-btn ${tab === t || (t === "observations" && tab === "discover") ? "active" : ""}`}
              onClick={() => setTab(t)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Tab content */}
      <div className="inv-body">
        {tab === "overview" && (
          <InvestigationOverview inv={inv} evidence={evidence} onTab={setTab} />
        )}

        {(tab === "observations" || tab === "discover") && (
          <div>
            <div style={{ display: "flex", gap: 2, marginBottom: 20, borderBottom: "2px solid var(--border)" }}>
              {(["observations", "discover"] as const).map((s) => (
                <button
                  key={s}
                  onClick={() => setTab(s)}
                  style={{
                    padding: "7px 14px", fontSize: 13, fontWeight: tab === s ? 600 : 400,
                    background: "none", border: "none", borderBottom: tab === s ? "2px solid var(--accent)" : "2px solid transparent",
                    marginBottom: -2, cursor: "pointer",
                    color: tab === s ? "var(--accent)" : "var(--text-secondary)",
                  }}
                >
                  {s === "observations" ? "Evidence" : "Discover"}
                </button>
              ))}
            </div>
            {tab === "observations" && (
              <ObservationsContent
                evidence={evidence}
                investigationId={inv.id}
                onDiscover={() => setTab("discover")}
              />
            )}
            {tab === "discover" && <DiscoveryPanel investigationId={inv.id} aoiGeojson={inv.aoi?.geometry_geojson ?? null} />}
          </div>
        )}

        {tab === "blind-spots" && (
          <div>
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Blind spots &amp; limitations</h2>
              <p>
                Observability limitations and structural blind spots for this investigation.
                Non-detection must not be interpreted as absence. Unknown values must remain unknown.
                Absence of a recorded limitation does not mean no blind spots exist — inspect Sensor Passports, coverage data and processing assumptions.
              </p>
            </div>
            <MissingMap investigationId={inv.id} aoiGeojson={inv.aoi?.geometry_geojson} />
            <TemporalAvailability investigationId={inv.id} hasAoi={!!inv.aoi} />
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Contributed limitations</h2>
              <p>Limitations people have recorded, kept apart from the computed missing map above.</p>
            </div>
            <LimitationsPanel investigationId={inv.id} />
            <div style={{ marginTop: 24 }}>
              <div className="page-header">
                <h2 style={{ fontSize: 16 }}>Dataset annotations</h2>
                <p>Spatial, temporal, whole-dataset and processing annotations. Each links to an exact evidence version and carries an epistemic class. Evidence version changes do not silently alter existing annotation context.</p>
              </div>
              <AnnotationPanel investigationId={inv.id} />
            </div>
          </div>
        )}

        {tab === "compare" && (
          <ComparisonStudio
            investigationId={inv.id}
            invTitle={inv.title ?? inv.slug}
            aoi={inv.aoi}
          />
        )}

        {tab === "interpretations" && (
          <div>
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Claims &amp; interpretations</h2>
              <p>Propositions supported, challenged or qualified by evidence. Epistemic class and review state are tracked separately. Contributions from different perspectives appear below.</p>
            </div>
            <ClaimList investigationId={inv.id} />
            <div style={{ marginTop: 24 }}>
              <div className="page-header">
                <h2 style={{ fontSize: 16 }}>Contributions</h2>
                <p>Governed submissions — observations, interpretations, challenges and proposals from participants. Each carries explicit consent. Epistemic class and review state are tracked independently.</p>
              </div>
              <ContributionList investigationId={inv.id} />
              <details style={{ marginTop: 16 }}>
                <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 600, color: "var(--text-secondary)" }}>
                  Submit a contribution
                </summary>
                <ContributionForm investigationId={inv.id} onCreated={() => setTab("interpretations")} />
              </details>
            </div>
          </div>
        )}

        {tab === "observe-next" && (
          <div>
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Observe next</h2>
              <p>Proposals for alternative or additional observations that could address a knowledge gap or blind spot. An accepted proposal means the idea was reviewed — not that fieldwork is complete or committed.</p>
            </div>
            <ProposalList investigationId={inv.id} onBlindSpots={() => setTab("blind-spots")} />
            <details style={{ marginTop: 16 }}>
              <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 600, color: "var(--text-secondary)" }}>
                Submit a proposal
              </summary>
              <ProposalForm investigationId={inv.id} onCreated={() => setTab("observe-next")} />
            </details>
          </div>
        )}

        {tab === "governance" && (
          <div>
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Governance</h2>
              <p>Review contributions from the Perspectives tab. Consent, withdrawal and review history are recorded per contribution. Withdrawal decisions have downstream consequences — restricted content must not be exposed through maps, tiles, exports or other data paths.</p>
            </div>
            <ContributionList investigationId={inv.id} />
          </div>
        )}

        {tab === "map" && (
          <div>
            <div className="page-header">
              <h2 style={{ fontSize: 16 }}>Spatial view</h2>
              <p>Spatial view of the study area. Toggle layers from completed jobs: NDVI products, and source previews (the provider's own true-colour image of an evidence version, for looking, not measuring).</p>
            </div>
            <section aria-labelledby="processing-heading" style={{ marginBottom: 24 }}>
              <h3 id="processing-heading" style={{ fontSize: 14, margin: "0 0 10px" }}>Processing jobs</h3>
              <ProcessingPanel investigationId={inv.id} />
            </section>
            <ComparisonMapView investigationId={inv.id} />
          </div>
        )}

      </div>
    </div>
  );
}
