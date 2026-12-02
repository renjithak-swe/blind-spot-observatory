import { useQuery } from "@tanstack/react-query";
import { evidenceApi } from "../api";
import { ApiError } from "../../../shared/api/client";
import { Spinner } from "../../../shared/components/Spinner";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";

function PassportRow({ label, value }: { label: string; value: string | null | undefined }) {
  const isUnknown = value == null || value === "UNKNOWN" || value === "";
  return (
    <div className="passport-row">
      <span className="passport-label">{label}</span>
      <span className={`passport-value ${isUnknown ? "unknown-value" : ""}`}>
        {isUnknown ? "Unknown" : String(value)}
      </span>
    </div>
  );
}

export function SensorPassport({ versionId }: { versionId: string }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["passport", versionId],
    queryFn: () => evidenceApi.passport(versionId),
  });

  if (isLoading) return <Spinner label="Loading sensor passport…" />;
  if (error) {
    if (error instanceof ApiError && error.status === 422) {
      return (
        <div style={{ padding: "12px 0", fontSize: 13, color: "var(--text-secondary)", fontStyle: "italic" }}>
          Sensor Passport not available — this evidence version has no linked catalogue snapshot.
          Register evidence via Discover to populate sensor characteristics.
        </div>
      );
    }
    return <ErrorMessage error={error} />;
  }
  if (!data) return null;

  return (
    <div>
      <div className="passport-section">
        <h4>Platform &amp; Instrument</h4>
        <PassportRow label="Platform" value={data.platform} />
        <PassportRow label="Instrument" value={data.instrument} />
        <PassportRow label="Collection" value={data.collection} />
        <PassportRow label="Processing level" value={data.processing_level} />
      </div>

      <div className="passport-section">
        <h4>Acquisition</h4>
        <PassportRow label="Date" value={data.acquisition_date} />
        <PassportRow label="Start" value={data.acquisition_start} />
        <PassportRow label="End" value={data.acquisition_end} />
        <PassportRow label="Cloud cover" value={data.cloud_cover_percent != null ? `${data.cloud_cover_percent}%` : null} />
      </div>

      <div className="passport-section">
        <h4>Spatial characteristics</h4>
        <PassportRow label="GSD" value={data.gsd_metres != null ? `${data.gsd_metres} m` : null} />
        <PassportRow label="Effective resolution" value={data.effective_resolution_metres} />
        <PassportRow label="CRS" value={data.crs} />
      </div>

      {data.bands.length > 0 && (
        <div className="passport-section">
          <h4>Spectral bands ({data.bands.length})</h4>
          {data.bands.map((b) => (
            <div key={b.name} className="passport-row">
              <span className="passport-label">{b.name}{b.common_name ? ` (${b.common_name})` : ""}</span>
              <span className="passport-value">{b.gsd_metres != null ? `${b.gsd_metres} m` : "GSD unknown"}</span>
            </div>
          ))}
        </div>
      )}

      {data.assets.length > 0 && (
        <div className="passport-section">
          <h4>Assets ({data.assets.length})</h4>
          {data.assets.map((a) => (
            <div key={a.key} className="passport-row">
              <span className="passport-label">{a.title ?? a.key}</span>
              <span className="passport-value">{a.roles.join(", ") || a.type || "—"}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
