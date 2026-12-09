// Screen 01-04 "How BSO works" (prototype 01 → 14, public policy page). States what the observatory
// does and does not claim. Governance rules are NOT published yet: this page says so rather than
// inventing agreements (M09; real policies are collaborative decisions).
import { Link } from "react-router-dom";
import { ScreenShell, card, serif } from "../../../shared/components/ScreenShell";
import { C } from "../../explore/pages/PlaceObservatoryPage";

const CLASSES = [
  ["Empirical", "Something measured or directly observed, with its method recorded."],
  ["Inferred", "Derived from observations by a stated method (an index, a model, a comparison)."],
  ["Situated", "Knowledge from lived experience, local history and practice. Not a measurement, and not lesser for that."],
  ["Speculative", "A hypothesis or creative proposal. Kept as a hypothesis until adequately supported."],
];
const PRINCIPLES = [
  "Not seeing something is not the same as it being absent. Unknown is not zero. Missing is not unchanged.",
  "A processing job that finished is not a statement that the result suits your question.",
  "Evidence versions are never edited. A change is a new version, and every derived product names its exact inputs and method.",
  "Uncertainty stays visible. There is no single confidence score.",
  "How a claim was classified (what kind of knowledge it is) and whether it has been reviewed are separate things.",
  "Nominal pixel size is not effective resolution; scene cloud cover is not usable coverage of your area; correlation is not cause.",
];

export function HowItWorksPage() {
  return (
    <ScreenShell back={{ to: "/", label: "Back to the welcome page" }} title="How the observatory works" subtitle="What it shows, what it cannot, and who decides." railPath="/">
      <div style={{ display: "grid", gap: 14, gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", alignItems: "start" }}>
        <section aria-labelledby="hw-kinds" style={card}>
          <h2 id="hw-kinds" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 20, color: C.ink }}>Many kinds of knowing</h2>
          <dl style={{ margin: 0, display: "grid", gap: 8, fontSize: 13, color: C.body }}>
            {CLASSES.map(([t, d]) => <div key={t}><dt style={{ fontWeight: 600, color: C.ink }}>{t}</dt><dd style={{ margin: 0 }}>{d}</dd></div>)}
          </dl>
        </section>
        <section aria-labelledby="hw-rules" style={card}>
          <h2 id="hw-rules" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 20, color: C.ink }}>What the observatory will not claim</h2>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: C.body, display: "grid", gap: 6 }}>{PRINCIPLES.map((p) => <li key={p}>{p}</li>)}</ul>
        </section>
        <section aria-labelledby="hw-steward" style={card}>
          <h2 id="hw-steward" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 20, color: C.ink }}>Stewardship</h2>
          <p style={{ fontSize: 13, color: C.body, margin: "0 0 6px" }}>You can explore without an account. Saving an area, running processing or contributing needs you to sign in, and nothing is saved until you ask.</p>
          <p role="note" style={{ fontSize: 13, color: C.body, margin: 0 }}>
            <strong>Not yet decided:</strong> who reviews contributions, the community rules and the participant agreement are collaborative decisions that have not been made, so none are published here.
            Review, consent and withdrawal mechanisms are being built (M08–M09); until the rules exist, no contribution is published publicly.
          </p>
        </section>
        <section aria-labelledby="hw-start" style={card}>
          <h2 id="hw-start" style={{ margin: "0 0 8px", fontFamily: serif, fontSize: 20, color: C.ink }}>Where to start</h2>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, display: "grid", gap: 6 }}>
            <li><Link to="/map" style={{ color: C.warn }}>Observe: choose a place and area</Link></li>
            <li><Link to="/explore/blind-spots" style={{ color: C.warn }}>Question: what the observations cannot show</Link></li>
            <li><Link to="/explore/question-lab" style={{ color: C.warn }}>Ask a question, without needing an answer</Link></li>
          </ul>
        </section>
      </div>
    </ScreenShell>
  );
}
