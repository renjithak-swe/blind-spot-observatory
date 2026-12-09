// Screen 06 Perspectives & Contribution Gateway (06-gateway.jpg). Starting points, not fixed identities.
import { Link } from "react-router-dom";
import { ScreenShell, card, serif } from "../../shared/components/ScreenShell";
import { EditorialImage } from "../../shared/components/EditorialImage";
import { C } from "../explore/pages/PlaceObservatoryPage";
import { PATHWAYS } from "./pathways";

export function PerspectivesGatewayPage() {
  return (
    <ScreenShell back={{ to: "/", label: "Back to the welcome page" }} kicker="Perspectives & contribution gateway" title="How do you see this place?" subtitle="Bring your perspective, question or observation to the observatory." railPath="/perspectives">
      <ul aria-label="Ways to contribute" style={{ listStyle: "none", margin: 0, padding: 0, display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))" }}>
        {PATHWAYS.map((p) => (
          <li key={p.slug} style={{ ...card, padding: 0, overflow: "hidden" }}>
            <Link to={p.slug === "question-lab" ? "/explore/question-lab" : `/perspectives/${p.slug}`} style={{ textDecoration: "none", color: C.ink, display: "block" }}>
              <EditorialImage id={p.image} sizes="(max-width: 760px) 90vw, 220px" style={{ aspectRatio: "3 / 2" }} />
              <div style={{ padding: 14 }}>
                <strong style={{ fontFamily: serif, fontSize: 21 }}>{p.title}</strong>
                <p style={{ fontSize: 13, color: C.body, margin: "4px 0 0" }}>{p.line} <span aria-hidden="true" style={{ color: C.warn }}>→</span></p>
              </div>
            </Link>
          </li>))}
      </ul>
      <p role="note" style={{ ...card, fontSize: 13, marginTop: 14 }}>These are starting points, not fixed identities. You can contribute in more than one way. Nothing you write is shared until you choose who may see it.</p>
    </ScreenShell>
  );
}
