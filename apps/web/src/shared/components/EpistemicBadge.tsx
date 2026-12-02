/** Epistemic class badge — the most important visual primitive in BSO.
 *  Uses color + text + icon so epistemic class is never conveyed by color alone.
 */

type EpistemicClass = "EMPIRICAL" | "INFERRED" | "SITUATED" | "SPECULATIVE";

const META: Record<EpistemicClass, { label: string; icon: string; cls: string }> = {
  EMPIRICAL:   { label: "Empirical",   icon: "◉", cls: "badge badge-empirical" },
  INFERRED:    { label: "Inferred",    icon: "◈", cls: "badge badge-inferred" },
  SITUATED:    { label: "Situated",    icon: "◎", cls: "badge badge-situated" },
  SPECULATIVE: { label: "Speculative", icon: "◇", cls: "badge badge-speculative" },
};

export function EpistemicBadge({ value }: { value: string }) {
  const m = META[value as EpistemicClass] ?? { label: value, icon: "·", cls: "badge badge-speculative" };
  return (
    <span className={m.cls} title={`Epistemic class: ${m.label}`} aria-label={`Epistemic class: ${m.label}`}>
      <span aria-hidden="true">{m.icon}</span>
      {m.label}
    </span>
  );
}
