/**
 * The place a guest is exploring, held in memory only (M03-S1, T31: no geometry in URLs).
 *
 * Pages pass the selection through this store instead of query parameters, so a bbox never
 * lands in browser history, server logs or a shared link. It is lost on reload; keeping an
 * exploration across sign-in is the explicit handoff (M03-S2). Cleared on sign-out.
 */
import { useSyncExternalStore } from "react";

export interface Bbox { w: number; s: number; e: number; n: number }
export interface PlaceSelection { bbox: Bbox; label: string; region: string }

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
