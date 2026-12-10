/**
 * The place a guest is exploring, held in memory only (M03-S1, T31: no geometry in URLs).
 *
 * Pages pass the selection through this store instead of query parameters, so a bbox never
 * lands in browser history, server logs or a shared link. It is lost on reload; keeping an
 * exploration across sign-in is the explicit handoff (M03-S2). Cleared on sign-out.
 */
import { useSyncExternalStore } from "react";
import type { CandidateItem } from "../../features/discovery/api";

export interface Bbox { w: number; s: number; e: number; n: number }
// ring: the drawn polygon's vertices when the area is not a rectangle (bbox is then its bounds).
// origin: "place" = the bounding box of a searched place (not its boundary); "user" = drawn,
// moved or typed by the user. window: the inquiry period chosen on Screen 02 (YYYY-MM-DD).
// compare: the catalogue candidates (2 to 8) chosen on Screen 03 for the Comparison Studio (03a).
export interface PlaceSelection { bbox: Bbox; ring?: [number, number][]; label: string; region: string; origin?: "place" | "user";
  window?: { start: string; end: string }; compare?: CompareCandidate[] }
export interface CompareCandidate { provider: string; collection: string; itemId: string; acquiredAt: string; item: CandidateItem }

let current: PlaceSelection | null = null;
const listeners = new Set<() => void>();

export function setPlaceSelection(next: PlaceSelection | null): void {
  current = next;
  listeners.forEach((l) => l());
}

export function getPlaceSelection(): PlaceSelection | null {
  return current;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function usePlaceSelection(): PlaceSelection | null {
  return useSyncExternalStore(subscribe, getPlaceSelection);
}

/** The ticked scenes, only if they were ticked for this saved area (same bounds): never another place's. */
export function scenesForArea(selection: PlaceSelection | null, aoiGeojson: string | null | undefined): CompareCandidate[] | undefined {
  if (!selection || !aoiGeojson) return undefined;
  const ring = (JSON.parse(aoiGeojson) as { coordinates: unknown[] }).coordinates.flat(Infinity) as number[];
  const xs = ring.filter((_, i) => i % 2 === 0), ys = ring.filter((_, i) => i % 2 === 1);
  const { w, s, e, n } = selection.bbox;
  const same = [[Math.min(...xs), w], [Math.min(...ys), s], [Math.max(...xs), e], [Math.max(...ys), n]].every(([a, b]) => Math.abs(a - b) < 1e-5);
  return same ? selection.compare : undefined;
}
