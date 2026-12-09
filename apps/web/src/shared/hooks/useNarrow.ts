import { useSyncExternalStore } from "react";

// True on phone-width screens: full-viewport pages stack their panels instead of side by side.
const QUERY = "(max-width: 760px)";
export function useNarrow(): boolean {
  return useSyncExternalStore(
    (cb) => { const m = window.matchMedia(QUERY); m.addEventListener("change", cb); return () => m.removeEventListener("change", cb); },
    () => window.matchMedia(QUERY).matches,
  );
}
