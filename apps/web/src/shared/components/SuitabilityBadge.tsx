type Suitability = "DIRECT" | "TRANSFORMED" | "CONDITIONAL" | "UNSUITABLE";

const META: Record<Suitability, { label: string; icon: string; cls: string }> = {
  DIRECT:      { label: "Direct",      icon: "✓", cls: "badge badge-direct" },
  TRANSFORMED: { label: "Transformed", icon: "⇄", cls: "badge badge-transformed" },
  CONDITIONAL: { label: "Conditional", icon: "!", cls: "badge badge-conditional" },
  UNSUITABLE:  { label: "Unsuitable",  icon: "✕", cls: "badge badge-unsuitable" },
};

export function SuitabilityBadge({ value }: { value: string }) {
  const m = META[value as Suitability] ?? { label: value, icon: "?", cls: "badge badge-conditional" };
  return (
    <span className={m.cls} title={`Comparison suitability: ${m.label}`}>
      <span aria-hidden="true">{m.icon}</span>
      {m.label}
    </span>
  );
}
