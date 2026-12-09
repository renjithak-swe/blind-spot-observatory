import { useQuery } from "@tanstack/react-query";
import { type InvestigationDetail, type EvidenceSummary, investigationsApi } from "../api";
import { InvestigationMap } from "../../../shared/map/InvestigationMap";

import { limitationsApi, type LimitationSummary } from "../../limitations/api";
import { comparisonsApi } from "../../comparisons/api";
import { proposalsApi } from "../../proposals/api";
import { claimsApi } from "../../claims/api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";

type Tab = "overview" | "observations" | "discover" | "compare" | "blind-spots" | "interpretations" | "observe-next" | "governance" | "map";

const CAT_LABEL: Record<string, string> = {
  OBSERVATION_AVAILABILITY: "Observation gap",
  DETECTION_CAPABILITY:     "Detection limit",
  INTERPRETATION_CAPABILITY:"Interpretation limit",
  PROCESSING:               "Processing limit",
  GOVERNANCE:               "Governance",
};

const SUIT_COLOR: Record<string, string> = {
  DIRECT:       "#166534",
  TRANSFORMED:  "#92400E",
  CONDITIONAL:  "#1D4ED8",
  UNSUITABLE:   "#991B1B",
};

function SuitBadge({ value }: { value: string }) {
  return (
    <span style={{
      fontSize: 11, fontWeight: 700, padding: "2px 7px", borderRadius: 4,
      color: SUIT_COLOR[value] ?? "var(--text-secondary)",
      background: "var(--surface-raised)",
      border: `1px solid ${SUIT_COLOR[value] ?? "var(--border)"}20`,
    }}>
      {value}
    </span>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div style={{ marginBottom: 24 }}>
      <div style={{
        fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em",
        color: "var(--text-secondary)", marginBottom: 10,
      }}>
        {title}
      </div>
      {children}
    </div>
  );
}

function ActionLink({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      style={{
        display: "inline-flex", alignItems: "center", gap: 4,
        fontSize: 12, fontWeight: 600,
        color: "var(--accent)", background: "none", border: "none",
        cursor: "pointer", padding: "4px 0", textDecoration: "none",
      }}
    >
      {label} →
    </button>
  );
}

export function InvestigationOverview({
  inv,
  evidence,
  onTab,
}: {
  inv: InvestigationDetail;
  evidence: EvidenceSummary[] | undefined;
  onTab: (tab: Tab) => void;
}) {
  const invId = inv.id;

  const { data: limitations } = useQuery({
    queryKey: ["limitations", invId],
    queryFn: () => limitationsApi.listForInvestigation(invId),
  });

  const { data: comparisons } = useQuery({
    queryKey: ["comparisons", invId],
    queryFn: () => comparisonsApi.list(invId),
  });

  const { data: questionsData } = useQuery({
    queryKey: ["investigation-questions", invId],
    queryFn: () => investigationsApi.questions(invId),
  });

  const { data: proposals } = useQuery({
    queryKey: ["proposals", invId],
    queryFn: () => proposalsApi.list(invId),
  });

  const { data: claims } = useQuery({
    queryKey: ["claims", invId],
    queryFn: () => claimsApi.list(invId),
  });

  const topLimitations = (limitations ?? []).slice(0, 3);
  const evidenceCount = evidence?.length ?? 0;
  const compCount = comparisons?.length ?? 0;
  const altQuestionsCount = questionsData?.alternatives?.length ?? 0;

  // Limitations without any linked proposal
  const proposalsByLimitation = new Set((proposals ?? []).map((p) => p.originating_limitation_id).filter(Boolean));
  const unaddressedLimitations = (limitations ?? []).filter((l) => !proposalsByLimitation.has(l.id));
  const pendingProposals = (proposals ?? []).filter((p) => p.status === "PROPOSED" || p.status === "UNDER_REVIEW");

  // Suitability breakdown
  const suitBreakdown = (comparisons ?? []).reduce<Record<string, number>>((acc, c) => {
    acc[c.suitability] = (acc[c.suitability] ?? 0) + 1;
    return acc;
  }, {});

  // Evidence by epistemic class
  const epistemicBreakdown = (evidence ?? []).reduce<Record<string, number>>((acc, e) => {
    acc[e.epistemic_class] = (acc[e.epistemic_class] ?? 0) + 1;
    return acc;
  }, {});

  return (
    <div style={{ padding: "16px 0" }}>
      {/* AOI minimap */}
      {inv.aoi?.geometry_geojson && (
        <Section title="Area of interest">
          <InvestigationMap
            aoiGeojson={inv.aoi.geometry_geojson}
            interactive={false}
            height={180}
          />
        </Section>
      )}

      {/* Evidence summary */}
      <Section title="Observations">
        {evidenceCount === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            No observations registered.{" "}
            <ActionLink label="Discover observations" onClick={() => onTab("discover")} />
          </div>
        ) : (
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <div style={{
              background: "var(--surface)", border: "1px solid var(--border)",
              borderRadius: 8, padding: "10px 16px", display: "flex", flexDirection: "column",
            }}>
              <span style={{ fontSize: 24, fontWeight: 700, lineHeight: 1 }}>{evidenceCount}</span>
              <span style={{ fontSize: 11, color: "var(--text-secondary)", marginTop: 2 }}>observation{evidenceCount !== 1 ? "s" : ""}</span>
            </div>
            {Object.entries(epistemicBreakdown).map(([cls, n]) => (
              <div key={cls} style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}>
                <EpistemicBadge value={cls} />
                <span style={{ color: "var(--text-secondary)" }}>{n}</span>
              </div>
            ))}
            <ActionLink label="Inspect observations" onClick={() => onTab("observations")} />
          </div>
        )}
      </Section>

      {/* Blind spots summary */}
      <Section title="Blind spots">
        {limitations === undefined ? null : topLimitations.length === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            <p style={{ margin: "0 0 6px" }}>No limitations recorded — this does not mean no blind spots exist.</p>
            <p style={{ margin: "0 0 8px", fontSize: 12 }}>
              Blind spots may remain unrecorded. Inspect Sensor Passports, coverage data and processing assumptions to identify what sensors cannot detect or what knowledge is missing.
            </p>
            <ActionLink label="Record a limitation" onClick={() => onTab("blind-spots")} />
          </div>
        ) : (
          <div>
            {topLimitations.map((lim: LimitationSummary) => (
              <div key={lim.id} style={{
                background: "var(--surface)", border: "1px solid var(--border)",
                borderRadius: 6, padding: "10px 12px", marginBottom: 8,
              }}>
                <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
                  <span style={{
                    fontSize: 10, fontWeight: 700, padding: "1px 6px", borderRadius: 3,
                    background: "var(--surface-raised)", border: "1px solid var(--border)",
                    color: "var(--text-secondary)", textTransform: "uppercase", letterSpacing: "0.06em",
                  }}>
                    {CAT_LABEL[lim.category] ?? lim.category}
                  </span>
                  <span style={{ fontSize: 12, fontWeight: 600 }}>{lim.limitation_type}</span>
                </div>
                <p style={{ margin: 0, fontSize: 13, color: "var(--text-secondary)" }}>{lim.description}</p>
              </div>
            ))}
            {(limitations?.length ?? 0) > 3 && (
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                +{(limitations?.length ?? 0) - 3} more ·{" "}
              </span>
            )}
            <ActionLink label="Explore blind spots" onClick={() => onTab("blind-spots")} />
          </div>
        )}
      </Section>

      {/* Comparisons */}
      <Section title="Comparison assessments">
        {compCount === 0 ? (
          <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            No comparison assessments.{" "}
            <ActionLink label="Create a comparison" onClick={() => onTab("compare")} />
          </div>
        ) : (
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center" }}>
            <div style={{
              background: "var(--surface)", border: "1px solid var(--border)",
              borderRadius: 8, padding: "10px 16px",
            }}>
              <span style={{ fontSize: 24, fontWeight: 700, lineHeight: 1 }}>{compCount}</span>
              <span style={{ display: "block", fontSize: 11, color: "var(--text-secondary)", marginTop: 2 }}>
                assessment{compCount !== 1 ? "s" : ""}
              </span>
            </div>
            {Object.entries(suitBreakdown).map(([suit, n]) => (
              <div key={suit} style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12 }}>
                <SuitBadge value={suit} />
                <span style={{ color: "var(--text-secondary)" }}>{n}</span>
              </div>
            ))}
            <ActionLink label="View comparisons" onClick={() => onTab("compare")} />
          </div>
        )}
      </Section>

      {/* What we can currently say — claims */}
      {(claims?.length ?? 0) > 0 && (
        <Section title="What we can currently say">
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {claims!.slice(0, 3).map((c) => (
              <div key={c.id} style={{
                background: "var(--surface)", border: "1px solid var(--border)",
                borderRadius: 6, padding: "10px 12px",
              }}>
                <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 6, flexWrap: "wrap" }}>
                  <EpistemicBadge value={c.epistemic_class} />
                  {c.review_state && c.review_state !== "NOT_REVIEWED" && (
                    <span className={`badge badge-status-${c.review_state.toLowerCase().replace(/_/g, "-")}`} style={{ fontSize: 10, padding: "2px 6px" }}>
                      {c.review_state.replace(/_/g, " ")}
                    </span>
                  )}
                  {(c.evidence_links?.length ?? 0) > 0 && (
                    <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {c.evidence_links!.length} evidence link{c.evidence_links!.length !== 1 ? "s" : ""}
                    </span>
                  )}
                </div>
                <p style={{ margin: 0, fontSize: 13, fontStyle: "italic", color: "var(--text-primary)", lineHeight: 1.5 }}>{c.statement}</p>
              </div>
            ))}
            {claims!.length > 3 && (
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                +{claims!.length - 3} more ·{" "}
              </span>
            )}
            <ActionLink label="View all claims" onClick={() => onTab("interpretations")} />
          </div>
        </Section>
      )}

      {/* What needs investigation */}
      {(unaddressedLimitations.length > 0 || pendingProposals.length > 0 || altQuestionsCount > 0) && (
        <Section title="What needs investigation">
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {unaddressedLimitations.length > 0 && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                <span style={{ color: "#D97706", fontWeight: 700 }}>⚠</span>
                <span style={{ color: "var(--text-primary)" }}>
                  {unaddressedLimitations.length} blind spot{unaddressedLimitations.length !== 1 ? "s" : ""} with no observation proposal yet
                </span>
                <ActionLink label="Explore" onClick={() => onTab("blind-spots")} />
              </div>
            )}
            {pendingProposals.length > 0 && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                <span style={{ color: "#1D4ED8", fontWeight: 700 }}>→</span>
                <span style={{ color: "var(--text-primary)" }}>
                  {pendingProposals.length} observation proposal{pendingProposals.length !== 1 ? "s" : ""} awaiting review
                </span>
                <ActionLink label="View" onClick={() => onTab("observe-next")} />
              </div>
            )}
            {altQuestionsCount > 0 && (
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
                <span style={{ color: "#6D28D9", fontWeight: 700 }}>?</span>
                <span style={{ color: "var(--text-primary)" }}>
                  {altQuestionsCount} alternative research question{altQuestionsCount !== 1 ? "s" : ""} contributed
                </span>
              </div>
            )}
          </div>
        </Section>
      )}

      {/* Next actions */}
      <Section title="Next actions">
        <div style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))",
          gap: 8,
        }}>
          {([
            { label: "Discover observations", tab: "discover" },
            { label: "Compare evidence", tab: "compare" },
            { label: "Investigate blind spots", tab: "blind-spots" },
            { label: "Add an annotation", tab: "blind-spots" },
            { label: "Contribute an interpretation", tab: "interpretations" },
            { label: "Propose an observation", tab: "observe-next" },
          ] as Array<{ label: string; tab: Tab }>).map(({ label, tab }) => (
            <button
              key={label}
              onClick={() => onTab(tab)}
              style={{
                textAlign: "left", padding: "10px 12px",
                background: "var(--surface)", border: "1px solid var(--border)",
                borderRadius: 6, fontSize: 13, cursor: "pointer",
                color: "var(--text-primary)",
                transition: "border-color 0.1s, background 0.1s",
              }}
              onMouseEnter={(e) => {
                (e.currentTarget as HTMLButtonElement).style.borderColor = "var(--accent)";
                (e.currentTarget as HTMLButtonElement).style.background = "var(--accent-light)";
              }}
              onMouseLeave={(e) => {
                (e.currentTarget as HTMLButtonElement).style.borderColor = "var(--border)";
                (e.currentTarget as HTMLButtonElement).style.background = "var(--surface)";
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </Section>
    </div>
  );
}
