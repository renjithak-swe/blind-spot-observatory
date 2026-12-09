// M06-S2 temporal availability: what one catalogue search returned over time, which registered scenes
// an assessment found unusable, gaps longer than the nominal revisit (never "absent"), an incomplete
// search, a provider failure, and the question's own periods. Timeline plus a table that is its text
// equivalent (T24). The server runs the search; nothing here decides a category.
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiFetch } from "../../shared/api/client";
import { discoveryApi } from "../discovery/api";

type Usability = "usable" | "unusable" | "not_assessed";
interface Acquisition { acquisition_key: string | null; acquired_at: string; returned_by_search: boolean;
  registered_versions: string[]; valid_share: number | null; usability: Usability }
interface Counts { acquisitions: number; unknown_identity: number; usable: number; unusable: number; not_assessed: number }
interface Gap { start: string; end: string; days: number; label: string }
interface PeriodResult { label: string; start: string; end: string; counts: Counts; status: string }
export interface TemporalResult {
  policy: { id: string; status: string; nominal_revisit_days: number; gap_tolerance_days: number; revisit_source: string;
    unusable_valid_share_below: number; limits: string[] } | null;
  window: { start: string; end: string };
  search: { outcome: string; complete: boolean; failure: { error: string; message: string } | null };
  counts: Counts; acquisitions: Acquisition[];
  missing_opportunities: { status: string; reason: string | null; nominal_revisit_days?: number; gaps: Gap[] };
  question_periods: PeriodResult[];
  record: { trace_id: string; retrieved_at: string; provider: string; provider_endpoint: string; collection: string;
    aoi_version_id: string; max_items: number; registered_scenes_considered: number; assessments_considered: number };
}

// Okabe-Ito, the Missing Map's colours; each status also has its own shape and label (never colour alone).
const STATUS: Record<Usability, { label: string; color: string }> = {
  usable: { label: "Usable (assessed)", color: "#009E73" },
  unusable: { label: "Unusable (assessed: almost no valid area)", color: "#E69F00" },
  not_assessed: { label: "Usability not assessed", color: "#CC79A7" },
};
const PERIOD_STATUS: Record<string, string> = {
  observed_usable: "At least one assessed-usable acquisition",
  acquired_not_confirmed_usable: "Acquired; none confirmed usable",
  not_observed: "No acquisition returned (not observed; not confirmed absent)",
  unknown: "Unknown: the search was incomplete or failed",
};
const OUTCOME: Record<string, string> = {
  complete: "Complete: every matching item was read",
  no_matches: "Complete: the catalogue returned no items",
  truncated: "Incomplete: results were capped",
  provider_failure: "Provider failure",
};
const day = (iso: string) => iso.slice(0, 10);

function Mark({ u, x, y }: { u: Usability; x: number; y: number }) {
  const c = STATUS[u].color;
  if (u === "usable") return <circle cx={x} cy={y} r={5} fill={c} stroke="var(--bg-card, #fff)" strokeWidth={2} />;
  if (u === "unusable") return <path d={`M${x - 5},${y - 5}L${x + 5},${y + 5}M${x + 5},${y - 5}L${x - 5},${y + 5}`} stroke={c} strokeWidth={2.5} />;
  return <circle cx={x} cy={y} r={4.5} fill="none" stroke={c} strokeWidth={2} />;
}

function Timeline({ r }: { r: TemporalResult }) {
  const W = 720, H = 92 + r.question_periods.length * 14, L = 12, R = 12, Y = 40;
  const t0 = Date.parse(r.window.start), t1 = Date.parse(r.window.end);
  const x = (iso: string) => L + ((Date.parse(iso) - t0) / (t1 - t0)) * (W - L - R);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Timeline of acquisitions and gaps; the tables below hold the same content">
      <defs>
        <pattern id="gap-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="6" stroke="#999" strokeWidth="1.5" />
        </pattern>
      </defs>
      {r.missing_opportunities.gaps.map((g) => (
        <rect key={g.start} x={x(g.start)} y={Y - 14} width={Math.max(1, x(g.end) - x(g.start))} height={28} fill="url(#gap-hatch)" opacity={0.5}>
          <title>{`${day(g.start)} → ${day(g.end)}: ${g.days} days, ${g.label}`}</title>
        </rect>
      ))}
      <line x1={L} x2={W - R} y1={Y} y2={Y} stroke="var(--border, #ccc)" />
      {r.acquisitions.map((a, i) => (
        <g key={`${a.acquisition_key ?? "u"}-${i}`}>
          <Mark u={a.usability} x={x(a.acquired_at)} y={Y} />
          <rect x={x(a.acquired_at) - 7} y={Y - 9} width={14} height={18} fill="transparent">
            <title>{`${a.acquired_at.slice(0, 16).replace("T", " ")} UTC · ${STATUS[a.usability].label}${a.valid_share != null ? ` · valid share ${(a.valid_share * 100).toFixed(1)} %` : ""}`}</title>
          </rect>
        </g>
      ))}
      <text x={L} y={Y + 26} fontSize={11} fill="var(--text-secondary, #555)">{day(r.window.start)}</text>
      <text x={W - R} y={Y + 26} fontSize={11} textAnchor="end" fill="var(--text-secondary, #555)">{day(r.window.end)}</text>
      {r.question_periods.map((p, i) => {
        const py = Y + 44 + i * 14;
        return (
          <g key={p.label + i}>
            <line x1={x(p.start)} x2={Math.max(x(p.start) + 2, x(p.end))} y1={py} y2={py} stroke="var(--text-primary, #222)" strokeWidth={2} />
            <text x={x(p.start)} y={py - 3} fontSize={10} fill="var(--text-primary, #222)">{p.label}</text>
          </g>
        );
      })}
    </svg>
  );
}

function Result({ r }: { r: TemporalResult }) {
  const mo = r.missing_opportunities;
  return (
    <div className="card" data-testid="temporal-result">
      <p style={{ fontSize: 13 }}>
        <strong>Search:</strong> {OUTCOME[r.search.outcome] ?? r.search.outcome} · {r.record.provider} / {r.record.collection} ·
        retrieved {r.record.retrieved_at.slice(0, 19).replace("T", " ")} UTC · no cloud filter · cap {r.record.max_items} items
      </p>
      {r.search.failure && <div className="error-box">Provider failure ({r.search.failure.error}): {r.search.failure.message}. Nothing is known from this search; registered scenes are still listed.</div>}
      <p style={{ fontSize: 13 }}>
        {r.counts.acquisitions} distinct acquisitions{r.counts.unknown_identity ? ` and ${r.counts.unknown_identity} items of unknown identity` : ""}:
        {" "}{r.counts.usable} usable, {r.counts.unusable} unusable, {r.counts.not_assessed} not assessed.
        {r.counts.not_assessed > 0 && " Assess a registered scene with the Missing Map above; unregistered scenes stay not assessed."}
      </p>
      <Timeline r={r} />
      <ul style={{ display: "flex", gap: 16, listStyle: "none", padding: 0, fontSize: 12, flexWrap: "wrap" }} aria-label="Legend">
        {(Object.keys(STATUS) as Usability[]).map((u) => (
          <li key={u} style={{ display: "flex", alignItems: "center", gap: 4 }}>
            <svg width={14} height={14} aria-hidden="true"><Mark u={u} x={7} y={7} /></svg>{STATUS[u].label}
          </li>
        ))}
        <li style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <svg width={14} height={14} aria-hidden="true"><rect width={14} height={14} fill="url(#gap-hatch)" opacity={0.5} /></svg>
          Gap longer than the nominal revisit
        </li>
      </ul>

      <h4 style={{ fontSize: 13, marginTop: 12 }}>Missing observation opportunities</h4>
      {mo.status !== "assessed" ? (
        <p style={{ fontSize: 13 }}>Not assessed: {mo.reason}</p>
      ) : mo.gaps.length === 0 ? (
        <p style={{ fontSize: 13 }}>No interval longer than the nominal {mo.nominal_revisit_days}-day revisit.</p>
      ) : (
        <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead><tr><th>From</th><th>To</th><th>Days</th><th>Meaning</th></tr></thead>
          <tbody>{mo.gaps.map((g) => <tr key={g.start}><td>{day(g.start)}</td><td>{day(g.end)}</td><td>{g.days}</td><td>{g.label}</td></tr>)}</tbody>
        </table>
      )}

      {r.question_periods.length > 0 && <>
        <h4 style={{ fontSize: 13, marginTop: 12 }}>Question periods</h4>
        <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
          <thead><tr><th>Period</th><th>From</th><th>To</th><th>Acquisitions</th><th>Reading</th></tr></thead>
          <tbody>{r.question_periods.map((p, i) => (
            <tr key={p.label + i}><td>{p.label}</td><td>{day(p.start)}</td><td>{day(p.end)}</td>
              <td>{p.counts.acquisitions + p.counts.unknown_identity}</td><td>{PERIOD_STATUS[p.status] ?? p.status}</td></tr>
          ))}</tbody>
        </table>
      </>}

      <h4 style={{ fontSize: 13, marginTop: 12 }}>Acquisitions</h4>
      <table className="data-table" style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
        <thead><tr><th>Acquired (UTC)</th><th>Identity</th><th>Returned by search</th><th>Registered</th><th>Usability</th><th>Valid share</th></tr></thead>
        <tbody>{r.acquisitions.map((a, i) => (
          <tr key={`${a.acquisition_key ?? "u"}-${i}`}>
            <td>{a.acquired_at.slice(0, 16).replace("T", " ")}</td><td>{a.acquisition_key ?? "unknown"}</td>
            <td>{a.returned_by_search ? "yes" : "no"}</td><td>{a.registered_versions.length || "no"}</td>
            <td>{STATUS[a.usability].label}</td><td>{a.valid_share != null ? `${(a.valid_share * 100).toFixed(1)} %` : "—"}</td>
          </tr>
        ))}</tbody>
      </table>

      {r.policy && (
        <details style={{ marginTop: 12, fontSize: 12 }}>
          <summary>Method and limits: <code>{r.policy.id}</code> ({r.policy.status})</summary>
          <p>Nominal revisit {r.policy.nominal_revisit_days} days; an interval is a gap only past {r.policy.nominal_revisit_days + r.policy.gap_tolerance_days} days, since pass times drift. {r.policy.revisit_source}</p>
          <p>Unusable means a missingness assessment found a valid share below {r.policy.unusable_valid_share_below * 100} % of the area.</p>
          <ul>{r.policy.limits.map((l) => <li key={l}>{l}</li>)}</ul>
          <p>Trace {r.record.trace_id} · endpoint {r.record.provider_endpoint} · area version {r.record.aoi_version_id} ·
            {" "}{r.record.registered_scenes_considered} registered scenes, {r.record.assessments_considered} assessments considered.</p>
        </details>
      )}
    </div>
  );
}

export function TemporalAvailability({ investigationId, hasAoi }: { investigationId: string; hasAoi: boolean }) {
  const { data: providers } = useQuery({ queryKey: ["discovery-providers"], queryFn: discoveryApi.providers, staleTime: 60_000 });
  const [provider, setProvider] = useState("earth_search");
  const [collection, setCollection] = useState("sentinel2_l2a_collection1");
  const [start, setStart] = useState(() => new Date(Date.now() - 90 * 864e5).toISOString().slice(0, 10));
  const [end, setEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [periods, setPeriods] = useState<Array<{ label: string; start: string; end: string }>>([]);
  const collections = providers?.find((p) => p.id === provider)?.collections ?? [];
  const mutation = useMutation({
    mutationFn: () => apiFetch<TemporalResult>(`/api/v1/investigations/${investigationId}/temporal-availability`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider, collection, datetime: { start: `${start}T00:00:00Z`, end: `${end}T23:59:59Z` },
        periods: periods.filter((p) => p.label && p.start && p.end)
          .map((p) => ({ label: p.label, start: `${p.start}T00:00:00Z`, end: `${p.end}T23:59:59Z` })),
      }),
    }),
  });
  const setPeriod = (i: number, k: "label" | "start" | "end", v: string) =>
    setPeriods((ps) => ps.map((p, j) => (j === i ? { ...p, [k]: v } : p)));
  return (
    <section style={{ marginBottom: 24 }} aria-labelledby="temporal-heading">
      <div className="page-header">
        <h2 id="temporal-heading" style={{ fontSize: 16 }}>Temporal availability</h2>
        <p>When this area was observed in one catalogue, and when it was not. A gap is an interval longer than the nominal
          revisit: expected under the nominal cadence, not a confirmed missed acquisition. An incomplete search makes no gap claim.</p>
      </div>
      <form className="card" style={{ marginBottom: 12 }} onSubmit={(e) => { e.preventDefault(); mutation.mutate(); }}>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <label className="form-label">Provider
            <select className="form-select" value={provider} onChange={(e) => { setProvider(e.target.value); setCollection(providers?.find((p) => p.id === e.target.value)?.collections[0] ?? ""); }}>
              {(providers ?? [{ id: provider, collections: [collection] }]).map((p) => <option key={p.id} value={p.id}>{p.id}</option>)}
            </select>
          </label>
          <label className="form-label">Collection
            <select className="form-select" value={collection} onChange={(e) => setCollection(e.target.value)}>
              {(collections.length ? collections : [collection]).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label className="form-label">From<input className="form-input" type="date" value={start} onChange={(e) => setStart(e.target.value)} /></label>
          <label className="form-label">To<input className="form-input" type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></label>
        </div>
        {periods.map((p, i) => (
          <div key={i} style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "end" }}>
            <label className="form-label">Question period<input className="form-input" value={p.label} maxLength={120}
              placeholder="e.g. after the flood" onChange={(e) => setPeriod(i, "label", e.target.value)} /></label>
            <label className="form-label">From<input className="form-input" type="date" value={p.start} onChange={(e) => setPeriod(i, "start", e.target.value)} /></label>
            <label className="form-label">To<input className="form-input" type="date" value={p.end} onChange={(e) => setPeriod(i, "end", e.target.value)} /></label>
            <button type="button" className="btn-secondary" onClick={() => setPeriods((ps) => ps.filter((_, j) => j !== i))}>Remove</button>
          </div>
        ))}
        {!hasAoi && <p style={{ fontSize: 12, color: "#92400E" }}>Set an investigation area first.</p>}
        {mutation.error && <div className="error-box">{String(mutation.error)}</div>}
        <div style={{ display: "flex", gap: 8 }}>
          <button type="submit" className="btn-primary" disabled={!hasAoi || mutation.isPending}>
            {mutation.isPending ? "Searching…" : "Assess availability"}
          </button>
          {periods.length < 5 && <button type="button" className="btn-secondary"
            onClick={() => setPeriods((ps) => [...ps, { label: "", start, end }])}>Add a question period</button>}
        </div>
      </form>
      {mutation.data && <Result r={mutation.data} />}
    </section>
  );
}
