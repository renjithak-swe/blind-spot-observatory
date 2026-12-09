// Screen 04 Blind Spot Explorer (04-blindspot.jpg), D-VS-1 slice E.
// Wraps the computed sections (Missing Map, Temporal availability) and the recorded ones
// (limitations, annotations) in the 04 structure. Computed and contributed stay separate.
// There is deliberately no "confidence" number or ring: uncertainty stays visible as classes
// (invariant 7); the Missing Map table already gives the shares per class.
import { useState, type ReactNode } from "react";
import { MissingMap } from "./MissingMap";
import { TemporalAvailability } from "./TemporalAvailability";
import { LimitationsPanel } from "../limitations/components/LimitationsPanel";
import { AnnotationPanel } from "../annotations/components/AnnotationPanel";

type View = "coverage" | "uncertainty" | "gaps";
const VIEWS: Array<{ key: View; label: string }> = [
  { key: "coverage", label: "Coverage" }, { key: "uncertainty", label: "Uncertainty" }, { key: "gaps", label: "Observation gaps" },
];

// Why blind spots arise: the limitation categories, each pointing at the view that shows it.
const WHY: Array<{ title: string; category: string; text: string; view: View | "compare" }> = [
  { title: "Cloud cover and unusable pixels", category: "OBSERVATION_AVAILABILITY", view: "coverage",
    text: "Optical imagery cannot see through cloud or shadow. The Missing Map shows which parts of the area were unusable for the method." },
  { title: "Resolution limits", category: "DETECTION_CAPABILITY", view: "coverage",
    text: "Nominal grid spacing is not effective resolution. Small features may be mixed with their surroundings, not seen." },
  { title: "Temporal gaps", category: "OBSERVATION_AVAILABILITY", view: "gaps",
    text: "Between two acquisitions nothing is observed. A gap is not “unchanged”, and a gap longer than the revisit is not confirmed absence." },
  { title: "Sensor differences", category: "INTERPRETATION_CAPABILITY", view: "compare",
    text: "Radar and optical sensors measure different properties. Differences between them are not automatically disagreement." },
];

// Typical limits of satellite observation, not findings about this place.
const MIGHT_BE_MISSING = [
  { t: "Water quality", d: "Not directly visible in satellite imagery." },
  { t: "Biodiversity", d: "Species and habitat health are not directly measured." },
  { t: "Local use and change", d: "Human activity needs ground evidence." },
];

const OBSERVE_BETTER = [
  "Use a higher-resolution observation (for example a drone)",
  "Add ground measurements (water quality, depth)",
  "Collect community observations (photos, field notes)",
  "Propose another observation approach",
];

const box = { background: "var(--bg-card, #fff)", border: "1px solid var(--border, #D4E4D0)", borderRadius: 12, padding: 14 } as const;

function Panel({ title, children, label }: { title: string; children: ReactNode; label: string }) {
  return <section aria-labelledby={label} style={box}><h3 id={label} style={{ margin: "0 0 8px", fontSize: 15 }}>{title}</h3>{children}</section>;
}

export function BlindSpotExplorer({ investigationId, aoiGeojson, hasAoi, question, onCompare, onObserveNext }: {
  investigationId: string; aoiGeojson: string | null | undefined; hasAoi: boolean; question: string | null;
  onCompare: () => void; onObserveNext: () => void;
}) {
  const [view, setView] = useState<View>("coverage");
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <header>
        <h2 style={{ margin: 0, fontFamily: "'Playfair Display', Georgia, serif", fontSize: 26 }}>Blind Spot Explorer</h2>
        <p style={{ margin: "2px 0 0", fontStyle: "italic" }}>What is missing, uncertain or beyond what these observations can tell us?</p>
        {question && <p style={{ margin: "4px 0 0", fontSize: 12 }}>Investigation question: {question}</p>}
        <p style={{ margin: "6px 0 0", fontSize: 12, color: "var(--text-secondary)" }}>
          Non-detection is not absence, and unknown is not zero. Absence of a recorded limitation does not mean there are no blind spots.
        </p>
      </header>

      <div role="group" aria-label="Blind spot view" style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
        {VIEWS.map((v) => (
          <button key={v.key} type="button" aria-pressed={view === v.key} onClick={() => setView(v.key)}
            className={view === v.key ? "btn-primary" : "btn-secondary"}>{v.label}</button>
        ))}
      </div>

      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <div style={{ gridColumn: "span 2", minWidth: 0 }}>
          {view === "coverage" && <MissingMap investigationId={investigationId} aoiGeojson={aoiGeojson} />}
          {view === "gaps" && <TemporalAvailability investigationId={investigationId} hasAoi={hasAoi} />}
          {view === "uncertainty" && (
            <div style={{ display: "grid", gap: 16 }}>
              <p style={{ fontSize: 12, margin: 0 }}>
                Uncertainty recorded by people. Computed uncertainty from the scene appears as the “obscured”, “quality unknown” and
                “unusable” classes in Coverage; no combined confidence score is offered.
              </p>
              <section>
                <h3 style={{ fontSize: 15 }}>Contributed limitations</h3>
                <p style={{ fontSize: 12 }}>Limitations people have recorded, kept apart from the computed missing map.</p>
                <LimitationsPanel investigationId={investigationId} />
              </section>
              <section>
                <h3 style={{ fontSize: 15 }}>Dataset annotations</h3>
                <p style={{ fontSize: 12 }}>Each links to an exact evidence version and carries an epistemic class.</p>
                <AnnotationPanel investigationId={investigationId} />
              </section>
            </div>
          )}
        </div>

        <Panel title="Why are there blind spots here?" label="bse-why">
          <p style={{ fontSize: 12, margin: "0 0 8px" }}>General reasons; whether each applies here is shown by the views, not assumed.</p>
          <ul style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 10 }}>
            {WHY.map((w) => (
              <li key={w.title}>
                <button type="button" onClick={() => (w.view === "compare" ? onCompare() : setView(w.view))}
                  style={{ all: "unset", cursor: "pointer", display: "block" }} aria-label={`${w.title}: ${w.text}`}>
                  <strong style={{ fontSize: 13 }}>{w.title} →</strong>
                  <span style={{ display: "block", fontSize: 12, color: "var(--text-secondary)" }}>{w.text}</span>
                  <span style={{ fontSize: 10, color: "var(--text-muted)" }}>{w.category}</span>
                </button>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
        <Panel title="What might be missing?" label="bse-missing">
          <p style={{ fontSize: 12, margin: "0 0 8px" }}>Typical limits of satellite observation, not findings about this place.</p>
          <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12 }}>
            {MIGHT_BE_MISSING.map((m) => <li key={m.t}><strong>{m.t}:</strong> {m.d}</li>)}
          </ul>
        </Panel>
        <Panel title="How could we observe this better?" label="bse-better">
          <ul style={{ margin: "0 0 10px", paddingLeft: 16, fontSize: 12 }}>
            {OBSERVE_BETTER.map((o) => <li key={o}>{o}</li>)}
          </ul>
          <button type="button" className="btn-primary" onClick={onObserveNext}>Propose an observation →</button>
        </Panel>
      </div>
    </div>
  );
}
