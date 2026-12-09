/**
 * The area a person selects: a rectangle (`bbox`, resizable by its handles) or a drawn polygon
 * (`ring`, reshaped by its vertices). `bbox` is always the bounds of the shape, for framing the map.
 * Pure functions only; no map or React here, so the rules are unit tested.
 */
import type { Bbox } from "./placeSelection";

export type Pos = [number, number];  // [lng, lat]
/** `ring` is open (first vertex not repeated) and present only for a drawn polygon. */
export interface Area { bbox: Bbox; ring?: Pos[] }
export type Handle = "nw" | "n" | "ne" | "e" | "se" | "s" | "sw" | "w";

const KM_PER_DEG = 111.32;
const MIN_SPAN_DEG = 0.0005;  // about 55 m: a rectangle cannot be dragged smaller than this
const MIN_RING_KM2 = 0.0001;

export const boundsOf = (ring: Pos[]): Bbox => ({
  w: Math.min(...ring.map((p) => p[0])), e: Math.max(...ring.map((p) => p[0])),
  s: Math.min(...ring.map((p) => p[1])), n: Math.max(...ring.map((p) => p[1])),
});

export const rectRing = (b: Bbox): Pos[] => [[b.w, b.s], [b.e, b.s], [b.e, b.n], [b.w, b.n]];
export const areaRing = (a: Area): Pos[] => a.ring ?? rectRing(a.bbox);

/** The GeoJSON polygon sent to the API: closed, counter-clockwise. */
export function areaPolygon(a: Area): { type: "Polygon"; coordinates: Pos[][] } {
  let r = areaRing(a);
  if (signedArea(r) < 0) r = [...r].reverse();
  return { type: "Polygon", coordinates: [[...r, r[0]]] };
}

/** Signed planar area of the ring in degrees² (positive = counter-clockwise). */
function signedArea(r: Pos[]): number {
  let s = 0;
  for (let i = 0; i < r.length; i++) { const [x1, y1] = r[i], [x2, y2] = r[(i + 1) % r.length]; s += x1 * y2 - x2 * y1; }
  return s / 2;
}

/** Area in km² (equirectangular at the ring's mid-latitude: fine for the small areas allowed here). */
export function ringAreaKm2(r: Pos[]): number {
  const b = boundsOf(r), k = Math.cos(((b.s + b.n) / 2) * Math.PI / 180);
  return Math.abs(signedArea(r)) * KM_PER_DEG * KM_PER_DEG * k;
}
export const areaKm2 = (a: Area): number => ringAreaKm2(areaRing(a));
export function areaLabel(a: Area): string {
  const km2 = areaKm2(a);
  return km2 < 1 ? `${km2.toFixed(2)} km²` : `${Math.round(km2).toLocaleString("en-GB")} km²`;
}

function crosses(a: Pos, b: Pos, c: Pos, d: Pos): boolean {
  const o = (p: Pos, q: Pos, r: Pos) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]));
  return o(a, b, c) !== o(a, b, d) && o(c, d, a) !== o(c, d, b) && o(a, b, c) !== 0 && o(a, b, d) !== 0 && o(c, d, a) !== 0 && o(c, d, b) !== 0;
}

/** Why a drawn ring cannot be used, or null. Refused, never repaired. */
export function validateRing(r: Pos[]): string | null {
  if (r.length < 3) return "A polygon needs at least three points.";
  if (r.some(([x, y]) => !Number.isFinite(x) || !Number.isFinite(y) || Math.abs(y) > 85 || Math.abs(x) > 180)) return "Every point must be within latitude ±85° and longitude ±180°.";
  const b = boundsOf(r);
  if (b.e - b.w > 180) return "An area across the 180° meridian is not supported.";
  for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) {
    if (j === i + 1 || (i === 0 && j === r.length - 1)) continue;  // neighbouring edges share a vertex
    if (crosses(r[i], r[(i + 1) % r.length], r[j], r[(j + 1) % r.length])) return "The edges cross each other. Move a point so the outline does not cross itself.";
  }
  if (ringAreaKm2(r) < MIN_RING_KM2) return "The shape has no area: the points are in a line or on top of each other.";
  return null;
}

export const centre = (a: Area): Pos => [(a.bbox.w + a.bbox.e) / 2, (a.bbox.s + a.bbox.n) / 2];

/** Move the whole area by (dx, dy) degrees, kept within latitude ±85 and longitude ±180. */
export function moveArea(a: Area, dx: number, dy: number): Area {
  const b = a.bbox;
  dx = Math.min(180 - b.e, Math.max(-180 - b.w, dx));
  dy = Math.min(85 - b.n, Math.max(-85 - b.s, dy));
  const bbox = { w: b.w + dx, e: b.e + dx, s: b.s + dy, n: b.n + dy };
  return a.ring ? { bbox, ring: a.ring.map(([x, y]) => [x + dx, y + dy] as Pos) } : { bbox };
}

/** Where each rectangle handle sits. */
export function handlePositions(b: Bbox): Record<Handle, Pos> {
  const mx = (b.w + b.e) / 2, my = (b.s + b.n) / 2;
  return { nw: [b.w, b.n], n: [mx, b.n], ne: [b.e, b.n], e: [b.e, my], se: [b.e, b.s], s: [mx, b.s], sw: [b.w, b.s], w: [b.w, my] };
}

/** Drag one rectangle handle to (lng, lat). The opposite sides stay put; the box never inverts or collapses. */
export function resizeRect(b: Bbox, h: Handle, lng: number, lat: number): Bbox {
  let { w, s, e, n } = b;
  const x = Math.min(180, Math.max(-180, lng)), y = Math.min(85, Math.max(-85, lat));
  if (h.includes("w")) w = Math.min(x, e - MIN_SPAN_DEG);
  if (h.includes("e")) e = Math.max(x, w + MIN_SPAN_DEG);
  if (h.includes("n")) n = Math.max(y, s + MIN_SPAN_DEG);
  if (h.includes("s")) s = Math.min(y, n - MIN_SPAN_DEG);
  return { w, s, e, n };
}

/** Drag one polygon vertex. The result may be invalid (crossing); the caller shows `validateRing`. */
export function moveVertex(r: Pos[], i: number, lng: number, lat: number): Pos[] {
  return r.map((p, k) => (k === i ? [Math.min(180, Math.max(-180, lng)), Math.min(85, Math.max(-85, lat))] as Pos : p));
}

/** An area from stored GeoJSON (a restored hand-over): a plain axis-aligned rectangle stays a rectangle; any other single polygon keeps its shape. */
export function areaFromGeometry(g: { type: string; coordinates: unknown }): Area {
  const polys = (g.type === "Polygon" ? [g.coordinates] : g.coordinates) as Pos[][][];
  const all = polys.flat(2);
  const bbox = boundsOf(all);
  if (g.type !== "Polygon") return { bbox };
  const ring = (polys[0][0] as Pos[]).slice(0, -1);
  const corners = new Set(rectRing(bbox).map((c) => c.join(",")));
  const isRect = ring.length === 4 && ring.every((p) => corners.has(p.join(",")));
  return isRect ? { bbox } : { bbox, ring };
}
