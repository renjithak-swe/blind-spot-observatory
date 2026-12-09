import { useState, useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { annotationsApi, type AnnotationSummary } from "../api";
import { EpistemicBadge } from "../../../shared/components/EpistemicBadge";
import { investigationsApi } from "../../investigations/api";
import { evidenceApi } from "../../evidence/api";
import { Spinner } from "../../../shared/components/Spinner";
import { InvestigationMap } from "../../../shared/map/InvestigationMap";

const TYPES = ["SPATIAL", "TEMPORAL", "WHOLE_DATASET", "PROCESSING"] as const;
type AnnotationType = typeof TYPES[number];

const TYPE_LABEL: Record<AnnotationType, string> = {
  SPATIAL:      "Spatial region",
  TEMPORAL:     "Temporal interval",
  WHOLE_DATASET:"Whole dataset",
  PROCESSING:   "Processing assumption",
};

const TYPE_STYLE: Record<AnnotationType, React.CSSProperties> = {
  SPATIAL:      { color: "#1D4ED8", background: "#EFF6FF", border: "1px solid #BFDBFE" },
  TEMPORAL:     { color: "#92400E", background: "#FEF3C7", border: "1px solid #FDE68A" },
  WHOLE_DATASET:{ color: "#065F46", background: "#F0FDF4", border: "1px solid #BBF7D0" },
  PROCESSING:   { color: "#374151", background: "#F3F4F6", border: "1px solid #E5E7EB" },
};

function typePill(t: string): React.CSSProperties {
  return {
    ...(TYPE_STYLE[t as AnnotationType] ?? {}),
    fontSize: 11,
    fontWeight: 700,
    padding: "2px 7px",
    borderRadius: 4,
    display: "inline-block",
  };
}

function bboxToGeoJson(minLon: string, minLat: string, maxLon: string, maxLat: string): Record<string, unknown> | null {
  const [w, s, e, n] = [minLon, minLat, maxLon, maxLat].map(Number);
  if ([w, s, e, n].some(isNaN)) return null;
  return {
    type: "Polygon",
    coordinates: [[[w, s], [e, s], [e, n], [w, n], [w, s]]],
  };
}

function AnnotationCard({ a }: { a: AnnotationSummary }) {
  return (
    <div className="card" style={{ marginBottom: 8 }}>
      <div style={{ display: "flex", gap: 8, alignItems: "flex-start", flexWrap: "wrap", marginBottom: 6 }}>
        <span style={typePill(a.annotation_type)}>{TYPE_LABEL[a.annotation_type as AnnotationType] ?? a.annotation_type}</span>
        <EpistemicBadge value={a.epistemic_class} />
        {a.has_geometry && (
          <span style={{ fontSize: 11, color: "var(--text-muted)", border: "1px solid var(--border)", borderRadius: 4, padding: "1px 5px" }}>
            ⬡ spatial
          </span>
        )}
      </div>
      <p style={{ margin: "0 0 4px", fontSize: 13 }}>{a.description}</p>
      {(a.temporal_start || a.temporal_end) && (
        <p style={{ margin: "0 0 4px", fontSize: 11, color: "var(--text-secondary)", fontFamily: "var(--font-mono)" }}>
          {a.temporal_start ? new Date(a.temporal_start).toLocaleDateString() : "open"}
          {" – "}
          {a.temporal_end ? new Date(a.temporal_end).toLocaleDateString() : "present"}
        </p>
      )}
      {a.evidence_version_id && (
        <p style={{ margin: 0, fontSize: 11, color: "var(--text-muted)" }}>
          Linked to evidence version <code style={{ fontSize: 11 }}>{a.evidence_version_id.slice(0, 8)}…</code>
        </p>
      )}
      <div style={{ marginTop: 4, fontSize: 10, color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
        {new Date(a.created_at).toLocaleString()}
      </div>
    </div>
  );
}

function CreateAnnotationForm({
  investigationId,
  onDone,
}: {
  investigationId: string;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [type, setType] = useState<AnnotationType>("SPATIAL");
  const [epistemic, setEpistemic] = useState("");
  const [description, setDescription] = useState("");
  const [minLon, setMinLon] = useState("");
  const [minLat, setMinLat] = useState("");
  const [maxLon, setMaxLon] = useState("");
  const [maxLat, setMaxLat] = useState("");
  const [tStart, setTStart] = useState("");
  const [tEnd, setTEnd] = useState("");
  const [evId, setEvId] = useState("");
  const [evVersionId, setEvVersionId] = useState("");

  const { data: evidenceList } = useQuery({
    queryKey: ["investigation-evidence", investigationId],
    queryFn: () => investigationsApi.evidence(investigationId),
  });

  const { data: versions } = useQuery({
    queryKey: ["evidence-versions", evId],
    queryFn: () => evidenceApi.versions(evId),
    enabled: !!evId,
  });

  const mutation = useMutation({
    mutationFn: () => {
      const geom = type === "SPATIAL" && minLon && minLat && maxLon && maxLat
        ? bboxToGeoJson(minLon, minLat, maxLon, maxLat)
        : undefined;
      return annotationsApi.create(investigationId, {
        annotation_type: type,
        epistemic_class: epistemic,
        description: description.trim(),
        geometry_geojson: geom ?? undefined,
        temporal_start: tStart || undefined,
        temporal_end: tEnd || undefined,
        evidence_version_id: evVersionId || undefined,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["annotations", investigationId] });
      onDone();
    },
  });

  const canSubmit = description.trim() && epistemic && (
    type !== "SPATIAL" || !(minLon || minLat || maxLon || maxLat) ||
    bboxToGeoJson(minLon, minLat, maxLon, maxLat) !== null
  );

  const bboxPreviewGeojson = useMemo(() => {
    if (type !== "SPATIAL") return null;
    const geom = bboxToGeoJson(minLon, minLat, maxLon, maxLat);
    return geom ? JSON.stringify(geom) : null;
  }, [type, minLon, minLat, maxLon, maxLat]);

  return (
    <form
      onSubmit={(e) => { e.preventDefault(); if (canSubmit) mutation.mutate(); }}
      style={{ background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: "var(--radius-md)", padding: "var(--spacing-lg)", marginBottom: "var(--spacing-lg)" }}
    >
      <h3 style={{ margin: "0 0 14px", fontSize: 14, fontWeight: 700 }}>Add annotation</h3>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Type
          <select className="form-select" value={type} onChange={(e) => setType(e.target.value as AnnotationType)}>
            {TYPES.map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
          </select>
        </label>
        <label className="form-label" style={{ margin: 0 }}>
          Epistemic class <span style={{ color: "#991B1B" }}>*</span>
          <select className="form-select" value={epistemic} required onChange={(e) => setEpistemic(e.target.value)}>
            <option value="">— choose class —</option>
            <option value="EMPIRICAL">Empirical — directly observed or measured</option>
            <option value="INFERRED">Inferred — derived from evidence or analysis</option>
            <option value="SITUATED">Situated — grounded in lived, local or practical knowledge</option>
            <option value="SPECULATIVE">Speculative — exploratory, hypothetical or imaginative</option>
          </select>
          {!epistemic && (
            <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
              These classes are not a quality ranking — a speculative annotation can be as valuable as an empirical one.
            </span>
          )}
        </label>
      </div>

      <label className="form-label" style={{ margin: "0 0 10px" }}>
        Description
        <textarea
          className="form-textarea" value={description} onChange={(e) => setDescription(e.target.value)}
          rows={3} required autoFocus
          placeholder={
            type === "SPATIAL" ? "Describe what is visible, uncertain or potentially missing in this region." :
            type === "TEMPORAL" ? "Describe the temporal gap, event or processing assumption for this interval." :
            type === "PROCESSING" ? "Describe the processing assumption, algorithm choice or parameter setting." :
            "Describe the characteristic or limitation of the whole dataset."
          }
        />
      </label>

      {type === "SPATIAL" && (
        <div style={{ marginBottom: 10 }}>
          <span style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", display: "block", marginBottom: 6 }}>
            Bounding box (WGS 84, optional)
          </span>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 6 }}>
            {[
              { label: "Min Lon", val: minLon, set: setMinLon, ph: "-180 … 180" },
              { label: "Min Lat", val: minLat, set: setMinLat, ph: "-90 … 90" },
              { label: "Max Lon", val: maxLon, set: setMaxLon, ph: "-180 … 180" },
              { label: "Max Lat", val: maxLat, set: setMaxLat, ph: "-90 … 90" },
            ].map(({ label, val, set, ph }) => (
              <label key={label} className="form-label" style={{ margin: 0 }}>
                <span style={{ fontSize: 10 }}>{label}</span>
                <input className="form-input" type="number" step="any" value={val} onChange={(e) => set(e.target.value)} placeholder={ph} style={{ padding: "4px 6px" }} />
              </label>
            ))}
          </div>
        </div>
      )}

      {bboxPreviewGeojson && (
        <div style={{ marginBottom: 10 }}>
          <span style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", display: "block", marginBottom: 4 }}>
            Bbox preview
          </span>
          <InvestigationMap aoiGeojson={bboxPreviewGeojson} interactive={false} height={160} />
        </div>
      )}

      {(type === "TEMPORAL" || type === "SPATIAL") && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
          <label className="form-label" style={{ margin: 0 }}>
            Temporal start (optional)
            <input className="form-input" type="datetime-local" value={tStart} onChange={(e) => setTStart(e.target.value)} />
          </label>
          <label className="form-label" style={{ margin: 0 }}>
            Temporal end (optional)
            <input className="form-input" type="datetime-local" value={tEnd} onChange={(e) => setTEnd(e.target.value)} />
          </label>
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 12 }}>
        <label className="form-label" style={{ margin: 0 }}>
          Linked evidence (optional)
          <select className="form-select" value={evId} onChange={(e) => { setEvId(e.target.value); setEvVersionId(""); }}>
            <option value="">— select evidence —</option>
            {evidenceList?.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
          </select>
        </label>
        {evId && (
          <label className="form-label" style={{ margin: 0 }}>
            Version
            <select className="form-select" value={evVersionId} onChange={(e) => setEvVersionId(e.target.value)}>
              <option value="">— select version —</option>
              {versions?.map((v) => <option key={v.id} value={v.id}>v{v.version_number} · {new Date(v.created_at).toLocaleDateString()}</option>)}
            </select>
          </label>
        )}
      </div>

      {mutation.error && <div className="error-box" style={{ marginBottom: 10 }}>{String(mutation.error)}</div>}

      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={mutation.isPending || !canSubmit}>
          {mutation.isPending ? "Saving…" : "Save annotation"}
        </button>
        <button type="button" onClick={onDone} style={{ padding: "7px 14px", fontSize: 13, background: "none", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", cursor: "pointer", color: "var(--text-secondary)" }}>
          Cancel
        </button>
      </div>
    </form>
  );
}

export function AnnotationPanel({ investigationId }: { investigationId: string }) {
  const [creating, setCreating] = useState(false);

  const { data, isLoading, error } = useQuery({
    queryKey: ["annotations", investigationId],
    queryFn: () => annotationsApi.list(investigationId),
  });

  if (isLoading) return <Spinner label="Loading annotations…" />;
  if (error) return <div className="error-box">{String(error)}</div>;

  return (
    <div>
      {creating ? (
        <CreateAnnotationForm investigationId={investigationId} onDone={() => setCreating(false)} />
      ) : (
        <div style={{ marginBottom: 16 }}>
          <button className="btn-primary" onClick={() => setCreating(true)}>+ Add annotation</button>
          <span style={{ marginLeft: 10, fontSize: 12, color: "var(--text-muted)" }}>
            Spatial (bbox), temporal interval, whole-dataset or processing annotations. All are linked to an exact evidence version.
          </span>
        </div>
      )}

      {!data?.length && !creating && (
        <div className="empty-state">
          <p>No annotations recorded for this investigation yet.</p>
          <p style={{ marginTop: 8, fontSize: 12 }}>Use annotations to flag visible, uncertain or missing features, temporal gaps, and processing assumptions.</p>
        </div>
      )}

      {data?.map((a) => <AnnotationCard key={a.id} a={a} />)}
    </div>
  );
}
