// Run: npm run test:unit (node --test, native type stripping; no extra test framework).
import assert from "node:assert/strict";
import { test } from "node:test";
import { approvedThumbnailUrl, itemThumbnailUrl } from "../../src/features/discovery/thumbnailPolicy.ts";

const HOST = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com";
const OK = `https://${HOST}/sentinel-2-c1-l2a/43/P/GQ/2024/3/S2A_T43PGQ_20240328T051856_L2A/L2A_PVI.jpg`;

test("approved provider + exact host + https is allowed and normalised", () => {
  assert.equal(approvedThumbnailUrl("earth_search", OK), OK);
  assert.equal(approvedThumbnailUrl("earth_search", OK.replace(HOST, HOST.toUpperCase())), OK);
  assert.equal(approvedThumbnailUrl("earth_search", OK.replace(HOST, `${HOST}:443`)), OK);
});

test("rejected: unsafe schemes, credentials, ports, malformed and relative URLs", () => {
  const bad = [
    OK.replace("https:", "http:"),
    "javascript:alert(1)",
    "data:image/svg+xml,<svg onload=alert(1)>",
    "blob:https://example.org/x",
    `https://user:pass@${HOST}/a.jpg`,
    `https://user@${HOST}/a.jpg`,
    `https://${HOST}:8443/a.jpg`,
    `https://${HOST}:80/a.jpg`,
    "/sentinel/a.jpg",
    `//${HOST}/a.jpg`,
    "https://",
    "not a url",
    "",
  ];
  for (const href of bad) assert.equal(approvedThumbnailUrl("earth_search", href), null, href);
});

test("rejected: look-alike hosts (no substring or suffix matching)", () => {
  const bad = [
    `https://${HOST}.evil.example/a.jpg`,
    `https://evil.${HOST}/a.jpg`,
    `https://${HOST}./a.jpg`,
    `https://x${HOST}/a.jpg`,
    `https://evil.example/${HOST}/a.jpg`,
    `https://evil.example/?u=https://${HOST}/a.jpg`,
    `https://evil.example#${HOST}`,
    `https://${HOST}@evil.example/a.jpg`,
    `https://${HOST}%2eevil.example/a.jpg`,
  ];
  for (const href of bad) assert.equal(approvedThumbnailUrl("earth_search", href), null, href);
});

test("rejected: unknown provider, disabled provider, inherited keys", () => {
  assert.equal(approvedThumbnailUrl("unknown", OK), null);
  assert.equal(
    approvedThumbnailUrl("copernicus", "https://catalogue.dataspace.copernicus.eu/odata/v1/Assets(x)/$value"),
    null,
  );
  assert.equal(approvedThumbnailUrl("constructor", OK), null);
  assert.equal(approvedThumbnailUrl("__proto__", OK), null);
});

test("itemThumbnailUrl: first approved thumbnail/overview asset, else null", () => {
  const assets = [
    { href: OK.replace(".jpg", ".tif"), roles: ["data"] },
    { href: "https://evil.example/a.jpg", roles: ["thumbnail"] },
    { href: OK, roles: ["overview"] },
  ];
  assert.equal(itemThumbnailUrl({ provider_id: "earth_search", assets }), OK);
  assert.equal(itemThumbnailUrl({ provider_id: "copernicus", assets }), null);
  assert.equal(itemThumbnailUrl({ provider_id: "earth_search", assets: assets.slice(0, 2) }), null);
  assert.equal(itemThumbnailUrl({ provider_id: "earth_search", assets: [] }), null);
});

test("itemThumbnailUrl: a thumbnail beats an earlier overview (live GeoTIFF preview)", () => {
  const assets = [{ href: OK.replace(".jpg", ".tif"), roles: ["overview"] }, { href: OK, roles: ["thumbnail"] }];
  assert.equal(itemThumbnailUrl({ provider_id: "earth_search", assets }), OK);
});
