// Screen routes An investigation id is opaque and
// authorised server-side; guests use the in-memory place selection (no geometry in URLs).
export type ScreenKey = "compare" | "blind-spots" | "ways-of-knowing" | "question-lab";
export const screenPath = (screen: ScreenKey, investigationId?: string): string =>
  investigationId ? `/investigations/${encodeURIComponent(investigationId)}/${screen}` : `/explore/${screen}`;
