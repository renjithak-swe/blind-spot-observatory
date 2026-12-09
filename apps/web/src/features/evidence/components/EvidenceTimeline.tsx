import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import type { EvidenceSummary } from "../../investigations/api";
import { evidenceApi } from "../api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";
import { Spinner } from "../../../shared/components/Spinner";

// Map real backend EvidenceKind values to observation categories per §5
const KIND_META: Record<string, { label: string; category: string; categoryColor: string; description: string }> = {
  SOURCE_OBSERVATION: {
    label: "Source observation",
    category: "Remote sensing / direct measurement",
    categoryColor: "#1D4ED8",
    description: "Raw satellite scene or in-situ reading. What it measures depends on the sensor — optical reflectance, radar backscatter, temperature. Check the Sensor Passport for instrument details.",
  },
  FIELD_OBSERVATION: {
    label: "Field observation",
    category: "Field observation",
    categoryColor: "#065F46",
    description: "Human observation made at a physical location. Spatially and temporally localised; subject to observer perspective and reporting constraints.",
  },
  DERIVED_PRODUCT: {
    label: "Derived product",
    category: "Derived indicator",
    categoryColor: "#7C3AED",
    description: "Computed from one or more source observations. Inherits all source limitations plus algorithm assumptions. NDVI is a derived product, not a direct measure of vegetation health.",
  },
  DOCUMENT: {
    label: "Document",
    category: "Secondary source",
    categoryColor: "#6B7280",
    description: "Written record, report or publication. Reflects the author's framing and may aggregate other evidence types.",
  },
  OTHER: {
    label: "Other",
    category: "Unclassified",
    categoryColor: "#6B7280",
    description: "Observation type not classified under a standard category. Review the full evidence record for details.",
  },
};

function kindMeta(kind: string) {
  return KIND_META[kind] ?? {
    label: kind.replace(/_/g, " ").toLowerCase(),
    category: "Unclassified",
    categoryColor: "#6B7280",
    description: "Observation type not classified. Inspect the Sensor Passport for characteristics.",
  };
}

// F3: show created_at labelled "registered", NOT as acquisition date
function VersionDates({ evidenceId }: { evidenceId: string }) {
  const { data: versions, isLoading } = useQuery({
    queryKey: ["evidence-versions", evidenceId],
    queryFn: () => evidenceApi.versions(evidenceId),
  });

  if (isLoading) return <Spinner label="" />;
  if (!versions?.length) return <span style={{ fontSize: 11, color: "var(--text-muted)" }}>No versions</span>;

  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 6 }}>
      {versions.map(v => (
        <span key={v.id} style={{
          fontSize: 10, padding: "2px 6px", borderRadius: 3,
          background: "var(--surface-raised)", border: "1px solid var(--border)",
          color: "var(--text-secondary)", fontFamily: "var(--font-mono)",
        }}>
          v{v.version_number} · registered {new Date(v.created_at).toLocaleDateString()}
        </span>
      ))}
      <span style={{ fontSize: 10, color: "var(--text-muted)", marginLeft: 2 }}>
        (acquisition dates in Sensor Passport)
      </span>
    </div>
  );
}

function EvidenceTimelineCard({ item, showDates }: { item: EvidenceSummary; showDates: boolean }) {
  const meta = kindMeta(item.evidence_kind);

  return (
    <div style={{
      background: "var(--surface-card)", border: "1px solid var(--border)",
      borderRadius: 8, padding: "12px 14px", minWidth: 220, maxWidth: 280,
    }}>
      <div style={{ marginBottom: 6 }}>
        <EpistemicBadge value={item.epistemic_class} />
      </div>
      <div style={{ fontWeight: 600, fontSize: 13, lineHeight: 1.3, marginBottom: 4 }}>
        {item.title}
      </div>
      <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
        {meta.label} · {item.version_count} version{item.version_count !== 1 ? "s" : ""}
      </div>
      {showDates && <VersionDates evidenceId={item.id} />}
    </div>
  );
}

interface Props {
  items: EvidenceSummary[];
  onDiscover?: () => void;
  investigationId?: string;
}

export function EvidenceTimeline({ items, onDiscover }: Props) {
  const [showDates, setShowDates] = useState(false);

  if (items.length === 0) {
    return (
      <div className="empty-state">
        <p>No evidence registered to this investigation yet.</p>
        {onDiscover && (
          <p style={{ marginTop: 8, fontSize: 12 }}>
            <button onClick={onDiscover} style={{ background: "none", border: "none", color: "var(--accent)", cursor: "pointer", fontWeight: 600, fontSize: 12, padding: 0 }}>
              Open Discover →
            </button>
            {" "}to search for and register satellite observations.
          </p>
        )}
      </div>
    );
  }

  // Group by observation category
  const groups: Record<string, { meta: ReturnType<typeof kindMeta>; items: EvidenceSummary[] }> = {};
  for (const item of items) {
    const meta = kindMeta(item.evidence_kind);
    if (!groups[meta.category]) groups[meta.category] = { meta, items: [] };
    groups[meta.category].items.push(item);
  }

  return (
    <div>
      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
          {items.length} observation source{items.length !== 1 ? "s" : ""} across {Object.keys(groups).length} type{Object.keys(groups).length !== 1 ? "s" : ""}
        </div>
        <button
          onClick={() => setShowDates(v => !v)}
          style={{ fontSize: 12, background: "none", border: "1px solid var(--border)", borderRadius: 4, padding: "3px 8px", cursor: "pointer", color: "var(--text-secondary)" }}
        >
          {showDates ? "Hide registration dates" : "Show registration dates"}
        </button>
      </div>

      {/* Scientific preamble */}
      <div style={{ marginBottom: 20, padding: "10px 14px", background: "var(--surface-raised)", borderRadius: 6, fontSize: 12, color: "var(--text-secondary)", border: "1px solid var(--border-subtle)" }}>
        Different observation types measure fundamentally different things. Optical satellite imagery, radar, model output and ground measurements are not interchangeable.
        Do not interpret an optical NDVI value as a direct measure of ecological health.
      </div>

      {/* Groups */}
      {Object.entries(groups).map(([category, { meta, items: groupItems }]) => (
        <div key={category} style={{ marginBottom: 24 }}>
          {/* Category header */}
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
            <span style={{
              display: "inline-block", width: 10, height: 10, borderRadius: 2,
              background: meta.categoryColor, flexShrink: 0,
            }} />
            <span style={{ fontWeight: 700, fontSize: 12, textTransform: "uppercase", letterSpacing: "0.08em", color: meta.categoryColor }}>
              {category}
            </span>
            <span style={{ fontSize: 11, color: "var(--text-muted)", borderLeft: "1px solid var(--border)", paddingLeft: 10 }}>
              {meta.description}
            </span>
          </div>

          {/* Horizontal scroll of cards for this category */}
          <div style={{ display: "flex", gap: 10, overflowX: "auto", paddingBottom: 4 }}>
            {groupItems.map(item => (
              <EvidenceTimelineCard key={item.id} item={item} showDates={showDates} />
            ))}
          </div>
        </div>
      ))}

      <div style={{ marginTop: 8, fontSize: 11, color: "var(--text-muted)" }}>
        Registration dates are when the evidence was recorded in BSO. Acquisition dates (when the sensor observed the scene) are in each version's Sensor Passport.
      </div>
    </div>
  );
}
