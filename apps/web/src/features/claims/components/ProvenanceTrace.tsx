import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { provenanceApi, type EvidenceLink } from "../api/provenance";
import { Spinner } from "../../../shared/components/Spinner";

function SourceLine({ link }: { link: EvidenceLink }) {
  const ev = link.evidence_version;
  const acq = ev.acquisition;
  const src = ev.source;

  return (
    <div className="provenance-link">
      <div className="provenance-row">
        <span className="provenance-rel">{link.relationship_type}</span>
        <span className="provenance-label">
          Evidence version {ev.version_number}
          <span style={{ color: "var(--text-muted)", fontFamily: "var(--font-mono)", fontSize: 10, marginLeft: 6 }}>
            {ev.evidence_version_id.slice(0, 8)}…
          </span>
        </span>
      </div>

      {acq && (
        <div className="provenance-child">
          <span className="provenance-connector">↳</span>
          <span className="provenance-label">
            Acquisition
            {acq.source_properties_summary?.platform && (
              <span className="kind-pill" style={{ marginLeft: 6 }}>
                {acq.source_properties_summary.platform}
              </span>
            )}
            {acq.source_properties_summary?.instrument && (
              <span style={{ color: "var(--text-muted)", fontSize: 11, marginLeft: 4 }}>
                {acq.source_properties_summary.instrument}
              </span>
            )}
          </span>
        </div>
      )}

      {src && (
        <div className="provenance-child">
          <span className="provenance-connector">↳</span>
          <span className="provenance-label">
            {src.provider_name} · {src.catalogue_name}
            {src.provider_item_id && (
              <span style={{ color: "var(--text-muted)", fontFamily: "var(--font-mono)", fontSize: 10, marginLeft: 6 }}>
                {src.provider_item_id.length > 40
                  ? src.provider_item_id.slice(0, 40) + "…"
                  : src.provider_item_id}
              </span>
            )}
          </span>
        </div>
      )}

      {link.derived_from.length > 0 && (
        <div className="provenance-child">
          <span className="provenance-connector">↳</span>
          <span className="provenance-label" style={{ color: "var(--text-secondary)" }}>
            Derived from {link.derived_from.length} source version{link.derived_from.length > 1 ? "s" : ""}
          </span>
        </div>
      )}

      {link.rationale && (
        <div style={{ marginTop: 4, marginLeft: 20, fontSize: 12, color: "var(--text-secondary)", fontStyle: "italic" }}>
          {link.rationale}
        </div>
      )}
    </div>
  );
}

export function ProvenanceTrace({ claimId }: { claimId: string }) {
  const [open, setOpen] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["provenance-claim", claimId],
    queryFn: () => provenanceApi.traceClaim(claimId),
    enabled: open,
  });

  return (
    <div className="provenance-trace">
      <button
        className="provenance-toggle"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <span aria-hidden="true">{open ? "▾" : "▸"}</span>
        Provenance
        {data && (
          <span style={{ marginLeft: 6, color: "var(--text-muted)", fontWeight: 400 }}>
            ({data.evidence_links.length} evidence link{data.evidence_links.length !== 1 ? "s" : ""})
          </span>
        )}
      </button>

      {open && (
        <div className="provenance-body">
          {isLoading && <Spinner label="Loading provenance…" />}
          {error && <div className="error-box">{String(error)}</div>}
          {data && data.evidence_links.length === 0 && (
            <p style={{ fontSize: 12, color: "var(--text-muted)", margin: 0 }}>
              No evidence links recorded for this claim.
            </p>
          )}
          {data && data.evidence_links.map((link, i) => (
            <SourceLine key={i} link={link} />
          ))}
        </div>
      )}
    </div>
  );
}
