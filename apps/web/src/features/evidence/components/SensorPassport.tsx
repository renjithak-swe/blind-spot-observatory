import { useQuery } from "@tanstack/react-query";
import { evidenceApi, type MetaField, type SensorPassport as Passport } from "../api";
import { ApiError } from "../../../shared/api/client";
import { Spinner } from "../../../shared/components/Spinner";
import { ErrorMessage } from "../../../shared/components/ErrorMessage";

function show(v: unknown): string {
  return Array.isArray(v) ? v.join(", ") : String(v);
}

// Unknown stays visibly unknown (never blank, never zero); derived values say so.
function Row({ label, field, unit = "" }: { label: string; field: MetaField | undefined; unit?: string }) {
  const unknown = !field || field.value == null || field.status === "UNKNOWN";
  return (
    <div className="passport-row">
      <span className="passport-label">{label}</span>
      <span className={`passport-value ${unknown ? "unknown-value" : ""}`}>
        {unknown ? "Unknown (not reported)" : `${show(field.value)}${unit}`}
        {!unknown && field.status === "DERIVED" && <span style={{ color: "var(--text-secondary)" }}> · derived by BSO</span>}
      </span>
    </div>
  );
}

function Plain({ label, value }: { label: string; value: string | null | undefined }) {
  return (
    <div className="passport-row">
      <span className="passport-label">{label}</span>
      <span className={`passport-value ${value ? "" : "unknown-value"}`}>{value || "Unknown"}</span>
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
  return <PassportView data={data} />;
}

/** Screen 03-04: the passport of a catalogue candidate, read live; nothing is registered or stored. */
export function CandidatePassport({ provider, collection, itemId }: { provider: string; collection: string; itemId: string }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["candidate-passport", provider, collection, itemId],
    queryFn: () => evidenceApi.candidatePassport(provider, collection, itemId),
    staleTime: 5 * 60_000,
  });
  if (isLoading) return <Spinner label="Reading the sensor passport from the provider…" />;
  if (error) return <ErrorMessage error={error} />;
  return data ? <PassportView data={data} /> : null;
}

export function PassportView({ data }: { data: Passport }) {
  return (
    <div>
      <div className="passport-section">
        <h4>Acquisition</h4>
        <Row label="Platform" field={data.acquisition.platform} />
        <Row label="Instrument" field={data.acquisition.instrument} />
        <Row label="Acquired" field={data.acquisition.acquisitionDatetime} />
        <Row label="Acquisition identity" field={data.acquisitionKey} />
        <Row label="Scene cloud cover (not AOI cover)" field={data.quality.sceneCloudCoverPercent} unit="%" />
      </div>

      <div className="passport-section">
        <h4>Source product</h4>
        <Row label="Processing baseline" field={data.processingBaseline} />
        <Row label="Licence" field={data.licence.identifier} />
        <Row label="Licence terms" field={data.licence.url} />
        {data.licence.note ? <Plain label="Licence record" value={data.licence.note} />
          : <Plain label="Licence recorded" value={data.licence.retrievedAt} />}
        {data.provenance.registered === false ? <>
          <Plain label="Registration" value={data.provenance.note} />
          <Plain label="Read from provider" value={data.provenance.retrievedAt} />
        </> : <>
          <Plain label="Catalogue snapshot" value={data.provenance.snapshotId} />
          <Plain label="Snapshot checksum (sha256)" value={data.provenance.snapshotChecksum} />
          <Plain label="Snapshot retrieved" value={data.provenance.retrievedAt} />
        </>}
      </div>

      {data.bands.length > 0 && (
        <div className="passport-section">
          <h4>Bands and value encoding ({data.bands.length})</h4>
          <p style={{ fontSize: 12, color: "var(--text-secondary)", margin: "0 0 8px" }}>
            Grid spacing is nominal, not effective resolution. Scale and offset are as the provider reports them.
          </p>
          {data.bands.map((b) => {
            const r = b.representation;
            const enc = [r.scale.value != null ? `scale ${r.scale.value}` : "scale unknown",
              r.offset.value != null ? `offset ${r.offset.value}` : "offset unknown",
              r.nodata.value != null ? `nodata ${r.nodata.value}` : "nodata unknown",
              r.dataType.value != null ? String(r.dataType.value) : "type unknown"].join(" · ");
            const name = b.commonName.value ?? b.bandName.value;
            return (
              <div key={`${b.assetKey}-${b.bandName.value ?? ""}`} className="passport-row">
                <span className="passport-label">{b.assetKey}{name ? ` (${show(name)})` : ""}</span>
                <span className="passport-value">
                  {b.nativeGridSpacingMetres.value != null ? `${b.nativeGridSpacingMetres.value} m grid` : "grid unknown"} · {enc}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
