// Run: npm run test:unit. Map and Area Selection, Blind Spot Explorer, Map and Area Selection and Many Ways of Knowing: refuse invalid input, never repair it.
import assert from "node:assert/strict";
import { test } from "node:test";
import { parseArea, parseWindow } from "../../src/features/explore/areaInput.ts";

test("bounds: valid input gives the same box; invalid input is refused, not clamped", () => {
  assert.deepEqual(parseArea("bounds", { n: "12.95", s: "12.9", e: "77.7", w: "77.6" }), { n: 12.95, s: 12.9, e: 77.7, w: 77.6 });
  assert.match(parseArea("bounds", { n: "12.9", s: "12.95", e: "77.7", w: "77.6" }) as string, /South must be less/);
  assert.match(parseArea("bounds", { n: "86", s: "12", e: "77.7", w: "77.6" }) as string, /-85 and 85/);
  assert.match(parseArea("bounds", { n: "1", s: "0", e: "-179", w: "179" }) as string, /180° meridian/);
  assert.match(parseArea("bounds", { n: "", s: "0", e: "1", w: "0" }) as string, /all four/);
});

test("centre and radius: a square containing the circle; edges past the meridian refused", () => {
  const b = parseArea("radius", { lat: "0", lon: "10", r: "11.132" });
  assert.ok(typeof b !== "string");
  assert.ok(Math.abs(b.n - 0.1) < 1e-9 && Math.abs(b.e - 10.1) < 1e-9);
  assert.match(parseArea("radius", { lat: "0", lon: "179.99", r: "5" }) as string, /180° meridian/);
  assert.match(parseArea("radius", { lat: "0", lon: "0", r: "0" }) as string, /radius/);
});

test("window: order, future start and the 365-day guest limit", () => {
  assert.deepEqual(parseWindow("2026-01-01", "2026-06-30", "2026-12-09"), { start: "2026-01-01", end: "2026-06-30" });
  assert.match(parseWindow("2026-06-30", "2026-01-01", "2026-12-09") as string, /before the start/);
  assert.match(parseWindow("2025-01-01", "2026-06-30", "2026-12-09") as string, /at most 365/);
  assert.match(parseWindow("2027-01-01", "2027-02-01", "2026-12-09") as string, /future/);
});
