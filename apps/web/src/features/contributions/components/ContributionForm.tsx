import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { contributionsApi, type CreateContributionRequest } from "../api";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { searchPlaces, type PlaceResult } from "../../../shared/api/places";

const CONTRIBUTION_TYPES = [
  { value: "OBSERVATION",    label: "Observation",        hint: "Something you directly observed or measured" },
  { value: "INTERPRETATION", label: "Interpretation",     hint: "What you think the evidence might mean" },
  { value: "CHALLENGE",      label: "Challenge",          hint: "An alternative reading or question" },
  { value: "NARRATIVE",      label: "Situated knowledge", hint: "Local, place-based or lived knowledge" },
  { value: "PROPOSAL",       label: "Proposal",           hint: "What should be observed or tried next" },
];

const EPISTEMIC_CLASSES = [
  { value: "EMPIRICAL",   label: "Empirical",   hint: "Directly observed or measured" },
  { value: "INFERRED",    label: "Inferred",    hint: "Derived from evidence or analysis" },
  { value: "SITUATED",    label: "Situated",    hint: "Grounded in lived, local or practical knowledge" },
  { value: "SPECULATIVE", label: "Speculative", hint: "Exploratory, hypothetical or imaginative" },
];

const PURPOSE_OPTIONS = ["RESEARCH", "EDUCATION", "POLICY", "MONITORING", "PUBLIC_ENGAGEMENT"];
const AUDIENCE_OPTIONS = ["PUBLIC", "INSTITUTIONAL", "RESTRICTED"];

type NominResult = PlaceResult;

function LocationPicker({ value, onChange }: { value: string; onChange: (name: string, geojson: string) => void }) {
  const [q, setQ] = useState(value);
  const [results, setResults] = useState<NominResult[]>([]);
  const [open, setOpen] = useState(false);
  const [point, setPoint] = useState<[number, number] | null>(null);
  const timer = useRef<AbortController | null>(null);  // the in-flight search
  const [searchError, setSearchError] = useState<string | null>(null);
  const mapRef = useRef<HTMLDivElement>(null);
  const mapInst = useRef<maplibregl.Map | null>(null);
  const markerRef = useRef<maplibregl.Marker | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function h(e: MouseEvent) { if (containerRef.current && !containerRef.current.contains(e.target as Node)) setOpen(false); }
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);

  useEffect(() => {
    if (!mapRef.current || mapInst.current) return;
    const map = new maplibregl.Map({
      container: mapRef.current,
      style: { version: 8, sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256 } }, layers: [{ id: "osm", type: "raster", source: "osm" }] },
      center: [78.5, 20], zoom: 3, interactive: true,
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    // Click to place pin
    map.on("click", (e) => {
      const { lng, lat } = e.lngLat;
      setPoint([lng, lat]);
      const geojson = JSON.stringify({ type: "Point", coordinates: [lng, lat] });
      const name = `${lat.toFixed(5)}, ${lng.toFixed(5)}`;
      onChange(name, geojson);
      setQ(name);
      if (markerRef.current) markerRef.current.setLngLat([lng, lat]);
      else {
        markerRef.current = new maplibregl.Marker({ color: "#1D4ED8" }).setLngLat([lng, lat]).addTo(map);
      }
    });
    mapInst.current = map;
    return () => { map.remove(); mapInst.current = null; markerRef.current = null; };
  }, []);

  useEffect(() => {
    const map = mapInst.current;
    if (!map || !point) return;
    if (markerRef.current) markerRef.current.setLngLat(point);
    else markerRef.current = new maplibregl.Marker({ color: "#1D4ED8" }).setLngLat(point).addTo(map);
    map.flyTo({ center: point, zoom: 13, animate: true });
  }, [point]);

  function search(v: string) {
    setQ(v);  // explicit submit only (A04): typing sends nothing
    if (v.length < 3) { setResults([]); setOpen(false); }
  }

  async function runSearch() {
    if (q.trim().length < 3) return;
    timer.current?.abort();
    const ctrl = new AbortController();
    timer.current = ctrl;
    setSearchError(null);
    try {
      const data = (await searchPlaces(q.trim(), ctrl.signal)).results;
      if (timer.current !== ctrl) return;  // superseded by a newer search
      setResults(data); setOpen(data.length > 0);
      if (data.length === 0) setSearchError("No places found. Try another name or click the map.");
    } catch (e) {
      if (!ctrl.signal.aborted) setSearchError(e instanceof Error ? e.message : "Search unavailable.");
    }
  }

  function pick(r: NominResult) {
    const lon = parseFloat(r.lon), lat = parseFloat(r.lat);
    setPoint([lon, lat]);
    const name = r.display_name.split(",").slice(0, 3).join(",").trim();
    const geojson = JSON.stringify({ type: "Point", coordinates: [lon, lat] });
    onChange(name, geojson);
    setQ(name); setOpen(false); setResults([]);
  }

  return (
    <div ref={containerRef}>
      <div style={{ position: "relative", marginBottom: 8 }}>
        <input className="form-input" value={q} onChange={(e) => search(e.target.value)} onFocus={() => results.length > 0 && setOpen(true)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void runSearch(); } }}
          aria-label="Place name (press Enter to search)"
          placeholder="Place name, then Enter, or click the map below" autoComplete="off" />
        {searchError && <div role="status" style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 4 }}>{searchError}</div>}
        {open && results.length > 0 && (
          <div style={{ position: "absolute", top: "100%", left: 0, right: 0, zIndex: 50, background: "var(--surface-card)", border: "1px solid var(--border)", borderRadius: 6, boxShadow: "0 4px 12px rgba(0,0,0,.12)", marginTop: 2, maxHeight: 200, overflowY: "auto" }}>
            {results.map((r) => (
              <button key={`${r.osm_type}${r.osm_id}`} type="button" onClick={() => pick(r)}
                style={{ display: "block", width: "100%", textAlign: "left", padding: "8px 12px", fontSize: 12, background: "none", border: "none", borderBottom: "1px solid var(--border)", cursor: "pointer", color: "var(--text-primary)" }}
                onMouseEnter={(e) => (e.currentTarget.style.background = "var(--accent-light)")}
                onMouseLeave={(e) => (e.currentTarget.style.background = "none")}>
                {r.display_name}
              </button>
            ))}
          </div>
        )}
      </div>
      <div ref={mapRef} style={{ height: 180, borderRadius: 6, border: "1px solid var(--border)", overflow: "hidden" }} />
      <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>Search or click the map to drop a pin.</div>
    </div>
  );
}

function buildContent(type: string, fields: Record<string, string>): Record<string, unknown> {
  switch (type) {
    case "OBSERVATION":
      return {
        observation: fields.what ?? "",
        location: fields.location || undefined,
        location_geojson: fields.location_geojson ? JSON.parse(fields.location_geojson) : undefined,
        observed_at: fields.when || undefined,
        uncertainty: fields.uncertainty || undefined,
      };
    case "INTERPRETATION":
      return {
        interpretation: fields.interpretation ?? "",
        basis: fields.basis ?? "",
        alternatives: fields.alternatives || undefined,
      };
    case "CHALLENGE":
      return {
        claim_challenged: fields.claim_challenged ?? "",
        alternative_explanation: fields.alternative ?? "",
        rationale: fields.rationale ?? "",
      };
    case "NARRATIVE":
      return {
        knowledge: fields.knowledge ?? "",
        time_period: fields.time_period || undefined,
        source: fields.source || undefined,
      };
    case "PROPOSAL":
      return {
        what_to_observe: fields.what_to_observe ?? "",
        method: fields.method ?? "",
        motivation: fields.motivation || undefined,
      };
    default:
      return {};
  }
}

function TypeFields({
  type,
  fields,
  set,
}: {
  type: string;
  fields: Record<string, string>;
  set: (key: string, value: string) => void;
}) {
  const ta = (key: string, label: string, placeholder: string, required = true) => (
    <label className="form-label" style={{ marginBottom: 10 }}>
      {label}{!required && <span style={{ fontWeight: 400, color: "var(--text-muted)" }}> (optional)</span>}
      <textarea
        className="form-textarea"
        rows={3}
        required={required}
        placeholder={placeholder}
        value={fields[key] ?? ""}
        onChange={(e) => set(key, e.target.value)}
      />
    </label>
  );
  const inp = (key: string, label: string, placeholder: string, required = true, type_ = "text") => (
    <label className="form-label" style={{ marginBottom: 10 }}>
      {label}{!required && <span style={{ fontWeight: 400, color: "var(--text-muted)" }}> (optional)</span>}
      <input
        className="form-input"
        type={type_}
        required={required}
        placeholder={placeholder}
        value={fields[key] ?? ""}
        onChange={(e) => set(key, e.target.value)}
      />
    </label>
  );

  if (type === "OBSERVATION") return (
    <>
      {ta("what", "What did you observe?", "Describe what you observed…")}
      <label className="form-label" style={{ marginBottom: 10 }}>
        Where? <span style={{ fontWeight: 400, color: "var(--text-muted)" }}>(optional)</span>
        <LocationPicker
          value={fields.location ?? ""}
          onChange={(name, geojson) => { set("location", name); set("location_geojson", geojson); }}
        />
      </label>
      {inp("when", "When?", "", false, "datetime-local")}
      {inp("uncertainty", "What are you uncertain about?", "Any caveats or unknowns…", false)}
    </>
  );

  if (type === "INTERPRETATION") return (
    <>
      {ta("interpretation", "What do you think the evidence might mean?", "Your interpretation…")}
      {ta("basis", "What is the basis for this interpretation?", "Evidence, experience or reasoning…")}
      {ta("alternatives", "What alternative explanations might apply?", "Other readings you considered…", false)}
    </>
  );

  if (type === "CHALLENGE") return (
    <>
      {inp("claim_challenged", "Which claim or question are you challenging?", "The claim or framing you disagree with…")}
      {ta("alternative", "What is your alternative explanation?", "Your different reading…")}
      {ta("rationale", "What evidence or experience informs this challenge?", "Your basis for challenging this…")}
    </>
  );

  if (type === "NARRATIVE") return (
    <>
      {ta("knowledge", "What do you know about this place?", "Your local or situated knowledge…")}
      {inp("time_period", "What time period does this knowledge refer to?", "e.g. 2010–2020, before the rains, etc.", false)}
      <label className="form-label" style={{ marginBottom: 10 }}>
        Source
        <select
          className="form-select"
          value={fields.source ?? ""}
          onChange={(e) => set("source", e.target.value)}
        >
          <option value="">— select source —</option>
          <option value="personal_observation">Personal observation</option>
          <option value="community_practice">Community practice</option>
          <option value="memory">Memory</option>
          <option value="research">Research or documentation</option>
          <option value="other">Other</option>
        </select>
      </label>
    </>
  );

  if (type === "PROPOSAL") return (
    <>
      {ta("what_to_observe", "What should be observed or tried differently?", "Your proposed observation or method…")}
      {ta("method", "What method, instrument or data source is proposed?", "How it could be done…")}
      {inp("motivation", "What blind spot or disagreement motivates this?", "The gap this would address…", false)}
    </>
  );

  return null;
}

export function ContributionForm({ investigationId, onCreated }: {
  investigationId: string;
  onCreated: () => void;
}) {
  const qc = useQueryClient();

  const [type, setType] = useState("OBSERVATION");
  const [epistemic, setEpistemic] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [purposes, setPurposes] = useState<string[]>([]);
  const [audiences, setAudiences] = useState<string[]>([]);
  const [aiAllowed, setAiAllowed] = useState(false);
  const [redistAllowed, setRedistAllowed] = useState(false);
  const [derivAllowed, setDerivAllowed] = useState(false);

  function setField(key: string, value: string) {
    setFields((prev) => ({ ...prev, [key]: value }));
  }

  function handleTypeChange(t: string) {
    setType(t);
    setFields({});
  }

  function togglePurpose(p: string) {
    setPurposes((prev) => prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]);
  }

  function toggleAudience(a: string) {
    setAudiences((prev) => prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]);
  }

  const mutation = useMutation({
    mutationFn: (body: CreateContributionRequest) => contributionsApi.create(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["contributions", investigationId] });
    },
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!epistemic) return;
    if (purposes.length === 0) return;
    mutation.mutate({
      investigation_id: investigationId,
      contribution_type: type,
      epistemic_class: epistemic,
      content: buildContent(type, fields),
      consent: {
        permitted_purposes: purposes,
        permitted_audiences: audiences,
        ai_processing_allowed: aiAllowed,
        redistribution_allowed: redistAllowed,
        derivative_use_allowed: derivAllowed,
      },
    });
  }

  const selectedType = CONTRIBUTION_TYPES.find((t) => t.value === type);

  if (mutation.isSuccess) {
    return (
      <div style={{ padding: "24px 0" }}>
        <div style={{ display: "flex", gap: 10, alignItems: "flex-start", padding: "14px 16px", background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 8, marginBottom: 16 }}>
          <span style={{ fontSize: 20, lineHeight: 1 }}>✓</span>
          <div>
            <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>Contribution submitted</div>
            <div style={{ fontSize: 13, color: "var(--text-secondary)", marginBottom: 6 }}>
              Your <strong>{selectedType?.label ?? type}</strong> contribution has been recorded.
              {epistemic && <span> Epistemic class: <strong>{EPISTEMIC_CLASSES.find((c) => c.value === epistemic)?.label ?? epistemic}</strong>.</span>}
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", lineHeight: 1.5 }}>
              <strong>What happens next:</strong> your contribution has been recorded and is listed under the Perspectives tab. A steward may review it. Its review state will be shown there.
            </div>
          </div>
        </div>
        <button className="btn-primary" onClick={onCreated}>Done — view contributions</button>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit} style={{ padding: "16px 0" }}>
      {/* Type selector */}
      <div style={{ marginBottom: 16 }}>
        <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 8 }}>
          What kind of contribution is this?
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {CONTRIBUTION_TYPES.map((t) => (
            <button
              key={t.value}
              type="button"
              title={t.hint}
              onClick={() => handleTypeChange(t.value)}
              style={{
                padding: "6px 12px", fontSize: 13, borderRadius: 6, cursor: "pointer",
                border: type === t.value ? "2px solid var(--accent)" : "1px solid var(--border)",
                background: type === t.value ? "var(--accent-light)" : "var(--surface)",
                color: type === t.value ? "var(--accent)" : "var(--text-primary)",
                fontWeight: type === t.value ? 600 : 400,
              }}
            >
              {t.label}
            </button>
          ))}
        </div>
        {selectedType && (
          <p style={{ margin: "6px 0 0", fontSize: 12, color: "var(--text-secondary)" }}>{selectedType.hint}</p>
        )}
      </div>

      {/* Type-specific fields */}
      <TypeFields type={type} fields={fields} set={setField} />

      {/* Epistemic class — no default, deliberate selection required */}
      <label className="form-label" style={{ marginBottom: 16 }}>
        What kind of contribution is this?
        <select
          className="form-select"
          value={epistemic}
          required
          onChange={(e) => setEpistemic(e.target.value)}
        >
          <option value="">— select a class —</option>
          {EPISTEMIC_CLASSES.map((c) => (
            <option key={c.value} value={c.value}>{c.label} — {c.hint}</option>
          ))}
        </select>
        {!epistemic && <span style={{ fontSize: 11, color: "var(--text-muted)" }}>Choose how to characterise this contribution — not a quality judgement</span>}
      </label>

      {/* Consent — visually distinct section */}
      <div style={{ marginBottom: 16, padding: "14px 16px", background: "var(--surface-bg)", border: "1px solid var(--border)", borderRadius: 6 }}>
        <div style={{ fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "var(--text-secondary)", marginBottom: 10 }}>
          How may this contribution be used?
        </div>
        <p style={{ fontSize: 12, color: "var(--text-muted)", margin: "0 0 10px", lineHeight: 1.5 }}>
          These permissions are recorded with your contribution. You can request withdrawal later, but previously derived outputs may not be fully reversible.
        </p>

        <fieldset style={{ border: "none", padding: 0, marginBottom: 10 }}>
          <legend style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 5 }}>
            Permitted purposes <span style={{ color: "#991B1B" }}>*</span>
          </legend>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {PURPOSE_OPTIONS.map((p) => (
              <label key={p} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, cursor: "pointer" }}>
                <input type="checkbox" checked={purposes.includes(p)} onChange={() => togglePurpose(p)} />
                {p.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase())}
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset style={{ border: "none", padding: 0, marginBottom: 10 }}>
          <legend style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 5 }}>Visibility</legend>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {AUDIENCE_OPTIONS.map((a) => (
              <label key={a} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, cursor: "pointer" }}>
                <input type="checkbox" checked={audiences.includes(a)} onChange={() => toggleAudience(a)} />
                {a.charAt(0) + a.slice(1).toLowerCase()}
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset style={{ border: "none", padding: 0 }}>
          <legend style={{ fontSize: 12, fontWeight: 600, color: "var(--text-secondary)", marginBottom: 5 }}>Additional permissions (not pre-selected)</legend>
          <div style={{ display: "flex", gap: 16, flexWrap: "wrap" }}>
            {[
              { label: "Allow AI processing", val: aiAllowed, set: setAiAllowed },
              { label: "Allow redistribution", val: redistAllowed, set: setRedistAllowed },
              { label: "Allow derivative use", val: derivAllowed, set: setDerivAllowed },
            ].map(({ label, val, set }) => (
              <label key={label} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, cursor: "pointer" }}>
                <input type="checkbox" checked={val} onChange={(e) => set(e.target.checked)} />
                {label}
              </label>
            ))}
          </div>
        </fieldset>
      </div>

      {mutation.error && (
        <div className="error-box" style={{ marginBottom: 8 }}>{String(mutation.error)}</div>
      )}

      <button
        type="submit"
        className="btn-primary"
        disabled={mutation.isPending || !epistemic || purposes.length === 0 || audiences.length === 0}
      >
        {mutation.isPending ? "Submitting…" : "Submit contribution"}
      </button>
    </form>
  );
}
