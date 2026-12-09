import { useQuery } from "@tanstack/react-query";
import { comparisonsApi } from "../api";
import { Spinner } from "../../../shared/components/Spinner";

function typeBadge(t: string) {
  if (t === "SENSOR_DISAGREEMENT") return <span className="badge badge-sensor">Sensor</span>;
  if (t === "PROCESSING_DISAGREEMENT") return <span className="badge badge-processing">Processing</span>;
  return <span className="badge badge-interpretation">Interpretation</span>;
}

export function DisagreementList({ assessmentId }: { assessmentId: string }) {
  const { data, isLoading } = useQuery({
    queryKey: ["disagreements", assessmentId],
    queryFn: () => comparisonsApi.disagreements(assessmentId),
  });

  if (isLoading) return <Spinner label="Loading disagreements…" />;
  if (!data?.length) return <p style={{ color: "var(--text-muted)", fontSize: 13 }}>No disagreements recorded.</p>;

  return (
    <div>
      {data.map((d) => (
        <div key={d.id} style={{ padding: "10px 0", borderBottom: "1px solid var(--border)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            {typeBadge(d.disagreement_type)}
            <span style={{ fontSize: 11, color: "var(--text-muted)", textTransform: "uppercase", fontWeight: 600 }}>{d.status}</span>
          </div>
          {d.interpretation && (
            <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-secondary)" }}>{d.interpretation}</p>
          )}
        </div>
      ))}
    </div>
  );
}
