/** Mockup 05 "What remains unanswered?": properties none of the scenes used can inform, from the registry. */
import type { CompareCandidate } from "../../shared/map/placeSelection";
import { C } from "../../shared/theme";
import { useCoverage, useNewestScenes } from "./SceneCoverage";

export function Unanswered({ aoi, chosen }: { aoi: { type: string; coordinates: unknown } | null; chosen: CompareCandidate[] | undefined }) {
  const newest = useNewestScenes(aoi, !chosen?.length);
  const scenes = chosen?.length ? chosen : newest.scenes;
  const cov = useCoverage(aoi, scenes);
  const note: React.CSSProperties = { margin: 0, fontSize: 12, color: C.body, lineHeight: 1.55 };
  return (
    <div style={{ margin: "10px 0" }}>
      <h3 style={{ margin: "0 0 6px", fontSize: 13, color: C.ink }}>What these scenes cannot tell you</h3>
      {!aoi ? <p style={note}>Choose a place to see what the satellite scenes of it cannot answer.</p>
        : newest.loading || cov.isLoading ? <p role="status" style={note}>Checking the scenes of this area…</p>
        : !cov.data ? <p style={note}>No scenes of this area could be read, so nothing is concluded.</p>
        : <>
          <p style={{ ...note, marginBottom: 8 }}>The {scenes.length} {chosen?.length ? "ticked" : "newest listed"} scenes cannot tell you about:</p>
          <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "grid", gap: 8 }}>
            {cov.data.unanswered.map((u) => (
              <li key={u.property} style={note}><strong style={{ color: C.ink }}>{u.label}</strong>
                <div>{u.could.length ? `Could be informed by: ${u.could.join("; ")}.` : "No method in the registry informs this. Unresolved, not impossible."}</div></li>
            ))}
          </ul>
          <p style={{ ...note, fontSize: 11, color: C.muted, marginTop: 8 }}>From the capability registry (not validated). A method listed is not data that exists for this place.</p>
        </>}
    </div>
  );
}
