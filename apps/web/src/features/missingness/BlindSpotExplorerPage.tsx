import { useScreenContext } from "../../shared/hooks/useScreenContext";
import { ScreenShell } from "../../shared/components/ScreenShell";
import { ErrorMessage } from "../../shared/components/ErrorMessage";
import { Spinner } from "../../shared/components/Spinner";
import { BlindSpotExplorer } from "./BlindSpotExplorer";

// Route: /investigations/:id/blind-spots (saved area) and /explore/blind-spots (guest, in-memory place).
export function BlindSpotExplorerPage() {
  const ctx = useScreenContext();
  return (
    <ScreenShell back={ctx.back} title="Blind Spot Explorer" subtitle="What is missing, uncertain or beyond what these observations can tell us?"
      place={ctx.label ? { label: ctx.label } : undefined}>
      {ctx.isLoading ? <Spinner label="Loading…" /> : ctx.error ? <ErrorMessage error={ctx.error} />
        : <BlindSpotExplorer investigationId={ctx.investigationId} aoiGeojson={ctx.aoiGeojson} hasAoi={ctx.hasAoi} selection={ctx.selection} />}
    </ScreenShell>
  );
}
