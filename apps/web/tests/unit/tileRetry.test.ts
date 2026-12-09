// Run: npm run test:unit
import assert from "node:assert/strict";
import { test } from "node:test";
import { fetchTileWithRetry } from "../../src/shared/map/tileRetry.ts";

const reply = (status: number, body = "png") =>
  new Response(status === 204 ? null : body, { status, headers: { "Retry-After": "0" } });

test("a shed (503) or rate-limited (429) tile is retried until it arrives", async () => {
  const answers = [503, 429, 200];
  const seen: number[] = [];
  const fake = (async () => { const s = answers.shift()!; seen.push(s); return reply(s); }) as typeof fetch;
  const buf = await fetchTileWithRetry("u", new AbortController().signal, fake);
  assert.equal(new TextDecoder().decode(buf), "png");
  assert.deepEqual(seen, [503, 429, 200]);
});

test("gives up after four tries, and never retries other errors", async () => {
  let n = 0;
  const busy = (async () => { n++; return reply(503); }) as typeof fetch;
  await assert.rejects(fetchTileWithRetry("u", new AbortController().signal, busy), /tile 503/);
  assert.equal(n, 4);
  n = 0;
  const gone = (async () => { n++; return reply(404); }) as typeof fetch;
  await assert.rejects(fetchTileWithRetry("u", new AbortController().signal, gone), /tile 404/);
  assert.equal(n, 1);
});

test("204 (outside the raster) is an empty transparent tile, not an error", async () => {
  const buf = await fetchTileWithRetry("u", new AbortController().signal, (async () => reply(204)) as typeof fetch);
  assert.ok(buf.byteLength > 0 && new Uint8Array(buf)[1] === 0x50);  // PNG signature
});
