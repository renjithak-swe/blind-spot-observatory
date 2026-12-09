// Accessible credits for every bundled editorial image. Image licences are separate from the code licence.
import { ScreenShell, card } from "../../../shared/components/ScreenShell";
import { EDITORIAL } from "../../../shared/components/EditorialImage";
import { C } from "../../explore/pages/PlaceObservatoryPage";

export function ImageCreditsPage() {
  return (
    <ScreenShell back={{ to: "/", label: "Back to the welcome page" }} title="Image credits" subtitle="Editorial pictures are illustrations, never observations of your area." railPath="/">
      <p style={{ fontSize: 13, color: C.body, maxWidth: 640 }}>The photographs and artwork around the observatory set the scene. They do not show the place you selected, and they are not evidence. Observations of your area come only from the catalogues, shown with their sources. Image licences are separate from the software licence.</p>
      <ul style={{ listStyle: "none", padding: 0, display: "grid", gap: 10, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
        {Object.entries(EDITORIAL).map(([id, e]) => (
          <li key={id} style={card}>
            <strong style={{ color: C.ink }}>{id.replaceAll("-", " ")}</strong>
            <div style={{ fontSize: 12, color: C.body }}>{e.credit}</div>
            <div style={{ fontSize: 12, color: C.body }}>Licence: <a href={e.licenceUrl} rel="noreferrer noopener" style={{ color: C.warn }}>{e.licence}</a> · <a href={e.source} rel="noreferrer noopener" style={{ color: C.warn }}>Source</a></div>
          </li>))}
      </ul>
    </ScreenShell>
  );
}
