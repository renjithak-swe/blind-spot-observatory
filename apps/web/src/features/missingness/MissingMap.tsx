// M06 Missing Map: where one observation can be used inside the area, and why not elsewhere.
// Deterministic assessment (worker missingness 1.0.0); map plus an equivalent table (T24).
// Contributed limitations stay separate (LimitationsPanel below it), never mixed in here.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { processingApi, type JobSummary } from "../processing/api";
import { investigationsApi } from "../investigations/api";
import { evidenceApi } from "../evidence/api";
import { InvestigationMap } from "../../shared/map/InvestigationMap";
import { experimentTileUrl } from "../../shared/map/tileProtocol";
import { Spinner } from "../../shared/components/Spinner";

// Same codes and colours as the API render rule (Okabe-Ito, colour-blind safe).
export const MISSINGNESS_CLASSES: Array<{ key: string; label: string; color: string }> = [
  { key: "valid", label: "Usable for the method", color: "#009E73" },
  { key: "obscured", label: "Obscured (cloud, shadow, cirrus)", color: "#56B4E9" },
  { key: "invalid_for_method", label: "Observed, unusable for the method", color: "#E69F00" },
  { key: "unknown", label: "Quality unknown", color: "#CC79A7" },
  { key: "nodata", label: "No data in the file", color: "#000000" },
  { key: "outside_footprint", label: "Not observed (outside the footprint)", color: "#999999" },
];
const POLICY = "s2-l2a-missingness/1";

// Latest finished missing-map assessment of an investigation (same query keys as MissingMap, so one fetch).
export function useLatestAssessment(investigationId: string | undefined) {
  const { data: jobs } = useQuery({ queryKey: ["processing-jobs", investigationId],
    queryFn: () => processingApi.listJobs(investigationId!), enabled: !!investigationId, refetchInterval: 10000 });
  const job = (jobs ?? []).filter((j) => j.operation_name === "missingness" && j.status === "SUCCEEDED")[0];
  const { data } = useQuery({ queryKey: ["manifest", job?.experiment_id], queryFn: () => processingApi.getManifest(job!.experiment_id), enabled: !!job });
  const method = data?.manifest.method;
  return { job, assessment: method?.assessment, policy: method?.policy, acquiredAt: method?.scope?.acquired_at as string | undefined };
}
const ha = (m2: number) => `${(m2 / 1e4).toFixed(2)} ha`;
const pct = (v: number) => `${(v * 100).toFixed(1)} %`;

function AssessForm({ investigationId, onDone }: { investigationId: string; onDone: () => void }) {
  const qc = useQueryClient();
  const [ev, setEv] = useState("");
  const [version, setVersion] = useState("");
  const { data: evidence } = useQuery({ queryKey: ["investigation-evidence", investigationId],
    queryFn: () => investigationsApi.evidence(investigationId) });
  const { data: inv } = useQuery({ queryKey: ["investigation", investigationId], queryFn: () => investigationsApi.get(investigationId) });
  const { data: versions } = useQuery({ queryKey: ["evidence-versions", ev], queryFn: () => evidenceApi.versions(ev), enabled: !!ev });
  const scenes = evidence?.filter((e) => e.evidence_kind === "SOURCE_OBSERVATION") ?? [];
  const mutation = useMutation({
    mutationFn: async () => {
      const scene = scenes.find((e) => e.id === ev);
      const exp = await processingApi.createExperiment({
        investigation_id: investigationId, name: `Missing map: ${scene?.title ?? "scene"}`.slice(0, 200),
        operation_name: "missingness", operation_version: "1.0.0", parameters: { policy: POLICY },
        aoi_version_id: inv!.aoi!.id, inputs: [{ evidence_version_id: version, input_role: "SCENE", input_order: 0 }],
      });
      return processingApi.queueJob(exp.experiment_id);
    },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["processing-jobs", investigationId] }); onDone(); },
  });
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (version && inv?.aoi) mutation.mutate(); }} className="card" style={{ marginBottom: 12 }}>
      <label className="form-label">
        Scene (source observation)
        <select className="form-select" value={ev} onChange={(e) => { setEv(e.target.value); setVersion(""); }}>
          <option value="">— select a scene —</option>
          {scenes.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
        </select>
      </label>
      {ev && (
        <label className="form-label">
          Version
          <select className="form-select" value={version} onChange={(e) => setVersion(e.target.value)}>
            <option value="">— select version —</option>
            {versions?.map((v) => <option key={v.id} value={v.id}>Version {v.version_number}</option>)}
          </select>
        </label>
      )}
      {!inv?.aoi && <p style={{ fontSize: 12, color: "#92400E" }}>Set an investigation area first.</p>}
      <p style={{ fontSize: 12, color: "var(--text-secondary)" }}>
        Policy <code>{POLICY}</code> for the NDVI method: each part of the area is classed once, by a fixed precedence; areas
        add up to the area's own size. Not validated by a scientific reviewer.
      </p>
      {mutation.error && <div className="error-box">{String(mutation.error)}</div>}
      <div style={{ display: "flex", gap: 8 }}>
        <button type="submit" className="btn-primary" disabled={!version || !inv?.aoi || mutation.isPending}>
          {mutation.isPending ? "Submitting…" : "Assess"}
        </button>
        <button type="button" className="btn-secondary" onClick={onDone}>Cancel</button>
      </div>
    </form>
  );
}

function Assessment({ job, aoiGeojson }: { job: JobSummary; aoiGeojson: string | null | undefined }) {
  const { data, error } = useQuery({ queryKey: ["manifest", job.experiment_id],
    queryFn: () => processingApi.getManifest(job.experiment_id) });
  if (error) return <div className="error-box">{String(error)}</div>;
  if (!data) return <Spinner label="Loading assessment…" />;
  const method = data.manifest.method;
  const a = method?.assessment;
  const policy = method?.policy;
  if (!a || !policy) return <p>This result has no assessment record.</p>;
  return (
    <div style={{ display: "grid", gap: 12 }}>
      <InvestigationMap aoiGeojson={aoiGeojson} height={360}
        layers={[{ id: job.experiment_id, tileUrl: experimentTileUrl(job.experiment_id), opacity: 0.85, label: "Missing map" }]} />
      <ul aria-label="Map legend" style={{ display: "flex", flexWrap: "wrap", gap: "4px 14px", listStyle: "none", margin: 0, padding: 0, fontSize: 12 }}>
        {MISSINGNESS_CLASSES.map((c) => (
          <li key={c.key}><span aria-hidden style={{ display: "inline-block", width: 12, height: 12, marginRight: 5, background: c.color, border: "1px solid #666", verticalAlign: "middle" }} />{c.label}</li>
        ))}
      </ul>
      <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
        <caption style={{ textAlign: "left", fontWeight: 600, marginBottom: 6 }}>
          Where the area can and cannot be used: {job.experiment_name} (text equivalent of the map)
        </caption>
        <thead>
          <tr><th scope="col" style={{ textAlign: "left" }}>Class (map colour)</th><th scope="col" style={{ textAlign: "right" }}>Area</th>
              <th scope="col" style={{ textAlign: "right" }}>Share of the area</th><th scope="col" style={{ textAlign: "left" }}>What it means</th></tr>
        </thead>
        <tbody>
          {MISSINGNESS_CLASSES.map((c) => (
            <tr key={c.key}>
              <th scope="row" style={{ textAlign: "left", fontWeight: 500 }}>
                <span aria-hidden style={{ display: "inline-block", width: 12, height: 12, marginRight: 6, background: c.color, border: "1px solid #666", verticalAlign: "middle" }} />
                {c.label}
              </th>
              <td style={{ textAlign: "right", fontFamily: "var(--font-mono)" }}>{ha(a.class_area_m2[c.key] ?? 0)}</td>
              <td style={{ textAlign: "right", fontFamily: "var(--font-mono)" }}>{a.class_share ? pct(a.class_share[c.key] ?? 0) : "unknown"}</td>
              <td style={{ fontSize: 12, color: "var(--text-secondary)" }}>{policy.definitions[c.key]}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr><th scope="row" style={{ textAlign: "left" }}>Total</th>
              <td style={{ textAlign: "right", fontFamily: "var(--font-mono)" }}>{ha(a.closure.sum_m2)}</td>
              <td colSpan={2} style={{ fontSize: 12 }}>
                Area of the polygon: {ha(a.aoi_area_m2)}; the classes add up to it within {pct(a.closure.relative_error)} (allowed {pct(a.closure.tolerance)}).
              </td></tr>
        </tfoot>
      </table>
      <div style={{ fontSize: 12, lineHeight: 1.6, color: "var(--text-secondary)" }}>
        <p style={{ margin: "0 0 6px" }}>
          <strong>Method:</strong> policy <code>{policy.id}</code>, {policy.validation === "NOT_VALIDATED" ? "not validated by a scientific reviewer" : policy.validation}.
          Precedence: {policy.precedence.join(" › ")}. Weights: {policy.area_weights}. Scene: {method?.scope?.acquired_at ?? "time unknown"}.
        </p>
        <p style={{ margin: "0 0 6px" }}><strong>What this cannot tell you:</strong> {policy.limits}</p>
        <p style={{ margin: "0 0 6px" }}>
          <strong>Detectability:</strong> the grid is 10 m nominal; that is not the effective resolution, and features smaller than a
          pixel may be mixed with their surroundings rather than seen. "Usable" means usable for this method, not that everything there was detected.
        </p>
        <p style={{ margin: 0 }}>
          <strong>Capability:</strong> NDVI measures how red and near-infrared light are reflected. It is not a direct measure of every
          ecological or environmental condition (for example water quality, soil, or what people experience there).
        </p>
      </div>
    </div>
  );
}

export function MissingMap({ investigationId, aoiGeojson }: { investigationId: string; aoiGeojson: string | null | undefined }) {
  const [assessing, setAssessing] = useState(false);
  const [selected, setSelected] = useState("");
  const { data: jobs, isLoading } = useQuery({ queryKey: ["processing-jobs", investigationId],
    queryFn: () => processingApi.listJobs(investigationId), refetchInterval: 10000 });
  const assessments = (jobs ?? []).filter((j) => j.operation_name === "missingness");
  const done = assessments.filter((j) => j.status === "SUCCEEDED");
  const current = done.find((j) => j.job_id === selected) ?? done[0];
  return (
    <section aria-labelledby="missing-map-heading" style={{ marginBottom: 24 }}>
      <div className="page-header">
        <h2 id="missing-map-heading" style={{ fontSize: 16 }}>Missing map</h2>
        <p>
          Where one observation can and cannot be used inside the area, and why: computed from the scene, not contributed.
          It does not find every blind spot.
        </p>
      </div>
      {assessing ? <AssessForm investigationId={investigationId} onDone={() => setAssessing(false)} />
        : <button className="btn-primary" style={{ marginBottom: 12 }} onClick={() => setAssessing(true)}>+ Assess a scene</button>}
      {isLoading && <Spinner label="Loading assessments…" />}
      {assessments.filter((j) => j.status !== "SUCCEEDED").map((j) => (
        <p key={j.job_id} style={{ fontSize: 12 }}>{j.experiment_name}: {j.status}{j.error_code ? ` (${j.error_code})` : ""}</p>
      ))}
      {!isLoading && done.length === 0 && <p style={{ fontSize: 12, color: "var(--text-muted)" }}>No assessment yet.</p>}
      {done.length > 1 && (
        <label className="form-label" style={{ marginBottom: 8 }}>
          Assessment
          <select className="form-select" value={current?.job_id} onChange={(e) => setSelected(e.target.value)}>
            {done.map((j) => <option key={j.job_id} value={j.job_id}>{j.experiment_name}</option>)}
          </select>
        </label>
      )}
      {current && <Assessment job={current} aoiGeojson={aoiGeojson} />}
    </section>
  );
}
