// Run: npm run test:unit. The shape rules behind drawing and resizing the area.
import assert from "node:assert/strict";
import { test } from "node:test";
import { areaFromGeometry, areaKm2, areaPolygon, boundsOf, moveArea, moveVertex, resizeRect, validateRing, type Pos } from "../../src/shared/map/areaGeometry.ts";

const SQUARE: Pos[] = [[77.6, 12.9], [77.7, 12.9], [77.7, 13.0], [77.6, 13.0]];

test("a drawn square is valid, has bounds and a closed counter-clockwise GeoJSON ring", () => {
  assert.equal(validateRing(SQUARE), null);
  const clockwise = [...SQUARE].reverse();
  const poly = areaPolygon({ bbox: boundsOf(clockwise), ring: clockwise });
  const ring = poly.coordinates[0];
  assert.deepEqual(ring[0], ring[ring.length - 1]);
  assert.equal(ring.length, 5);
  assert.deepEqual(ring.slice(0, 4), SQUARE);  // reversed back to counter-clockwise
  assert.ok(Math.abs(areaKm2({ bbox: boundsOf(SQUARE), ring: SQUARE }) - 0.1 * 0.1 * 111.32 * 111.32 * Math.cos(12.95 * Math.PI / 180)) < 1);
});

test("invalid shapes are refused with a reason, never repaired", () => {
  assert.match(validateRing([[0, 0], [1, 1]]) as string, /at least three/);
  assert.match(validateRing([[0, 0], [1, 1], [2, 2]]) as string, /no area/);
  assert.match(validateRing([[0, 0], [1, 1], [1, 0], [0, 1]]) as string, /cross/);  // a bow tie
  assert.match(validateRing([[0, 0], [1, 0], [1, 90]]) as string, /±85/);
  assert.match(validateRing([[-100, 0], [100, 0], [0, 10]]) as string, /180° meridian/);
});

test("moving keeps size and shape and stops at the map edge", () => {
  const a = { bbox: boundsOf(SQUARE), ring: SQUARE };
  const m = moveArea(a, 0.5, -0.5);
  assert.deepEqual(m.ring![0], [78.1, 12.4]);
  assert.ok(Math.abs((m.bbox.e - m.bbox.w) - 0.1) < 1e-9);
  assert.equal(moveArea({ bbox: { w: 179.9, s: 0, e: 180, n: 1 } }, 5, 0).bbox.e, 180);
});

test("rectangle handles resize one side or a corner and never invert", () => {
  const b = { w: 77.6, s: 12.9, e: 77.7, n: 13.0 };
  assert.deepEqual(resizeRect(b, "e", 77.9, 0), { w: 77.6, s: 12.9, e: 77.9, n: 13.0 });
  assert.deepEqual(resizeRect(b, "nw", 77.5, 13.2), { w: 77.5, s: 12.9, e: 77.7, n: 13.2 });
  const flipped = resizeRect(b, "w", 78.0, 0);  // dragged past the east side
  assert.ok(flipped.w < flipped.e && flipped.e === 77.7);
});

test("moving one vertex changes only that vertex", () => {
  const r = moveVertex(SQUARE, 2, 77.8, 13.1);
  assert.deepEqual(r[2], [77.8, 13.1]);
  assert.deepEqual([r[0], r[1], r[3]], [SQUARE[0], SQUARE[1], SQUARE[3]]);
});

test("a restored hand-over keeps a drawn shape and turns a plain rectangle back into a rectangle", () => {
  const rect = { type: "Polygon", coordinates: [[[77.6, 12.9], [77.7, 12.9], [77.7, 13.0], [77.6, 13.0], [77.6, 12.9]]] };
  assert.deepEqual(areaFromGeometry(rect), { bbox: { w: 77.6, s: 12.9, e: 77.7, n: 13.0 } });
  const tri = { type: "Polygon", coordinates: [[[77.6, 12.9], [77.7, 12.9], [77.65, 13.0], [77.6, 12.9]]] };
  const a = areaFromGeometry(tri);
  assert.equal(a.ring?.length, 3);
  assert.deepEqual(a.bbox, { w: 77.6, s: 12.9, e: 77.7, n: 13.0 });
});
