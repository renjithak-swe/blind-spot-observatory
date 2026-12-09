// Pure rules for the Screen 02 area and time inputs (02-04, 02-05). Refuse, never repair.
import type { Bbox } from "../../shared/map/placeSelection";

export type Mode = "bounds" | "radius";
export const KM_PER_DEG = 111.32;

/** Returns a bbox or the reason it is refused. Pure: exported for the unit test. */
export function parseArea(mode: Mode, v: Record<string, string>): Bbox | string {
  const num = (k: string) => (v[k]?.trim() === "" || v[k] === undefined ? NaN : Number(v[k]));
  if (mode === "bounds") {
    const [n, s, e, w] = ["n", "s", "e", "w"].map(num);
    if ([n, s, e, w].some(Number.isNaN)) return "Enter all four bounds as decimal degrees.";
    if (n > 85 || s < -85) return "Latitude must be between -85 and 85.";
    if (e > 180 || w < -180) return "Longitude must be between -180 and 180.";
    if (s >= n) return "South must be less than north.";
    if (w >= e) return "West must be less than east (an area across the 180° meridian is not supported).";
    return { n, s, e, w };
  }
  const [lat, lon, r] = ["lat", "lon", "r"].map(num);
  if ([lat, lon, r].some(Number.isNaN)) return "Enter the centre and the radius.";
  if (r <= 0 || r > 200) return "The radius must be more than 0 and at most 200 km.";
  const dLat = r / KM_PER_DEG, dLon = r / (KM_PER_DEG * Math.max(Math.cos((lat * Math.PI) / 180), 0.01));
  const b = { n: lat + dLat, s: lat - dLat, e: lon + dLon, w: lon - dLon };
  if (b.n > 85 || b.s < -85) return "The area would pass latitude ±85.";
  if (b.e > 180 || b.w < -180) return "The area would cross the 180° meridian, which is not supported.";
  return b;
}


/** Default area: a small square (about 4.4 km across) around a clicked point or a searched place's centre.
 *  Sentinel-2 covers the whole Earth; the area is small so it can be analysed, never because the satellite
 *  only sees small places. A place's own extent (often a whole city) is not used as the area. */
export const DEFAULT_AREA_HALF_DEG = 0.02;
export function areaAround(lon: number, lat: number, half = DEFAULT_AREA_HALF_DEG) {
  return { w: lon - half, s: lat - half, e: lon + half, n: lat + half };
}

/** The default inquiry window: the last 5 days (about one Sentinel-2 revisit). A short window often finds no scene; the pages say so and ask for a longer one. */
export const DEFAULT_WINDOW_DAYS = 5;
export function defaultWindow(now: Date = new Date()): { start: string; end: string } {
  return { start: new Date(now.getTime() - DEFAULT_WINDOW_DAYS * 864e5).toISOString().slice(0, 10), end: now.toISOString().slice(0, 10) };
}

/** 02-05: an inquiry window. Dates are YYYY-MM-DD (UTC days). Guests may ask for at most 365 days. */
export function parseWindow(start: string, end: string, today = new Date().toISOString().slice(0, 10)): { start: string; end: string } | string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start) || !/^\d{4}-\d{2}-\d{2}$/.test(end)) return "Enter both dates.";
  if (end < start) return "The end date is before the start date.";
  if (start > today) return "The start date is in the future.";
  const days = (Date.parse(end) - Date.parse(start)) / 864e5;
  if (days > 365) return `The window is ${Math.round(days)} days; at most 365 days.`;
  return { start, end };
}
