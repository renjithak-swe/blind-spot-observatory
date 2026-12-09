// Which provider thumbnail URLs the browser may load (M02-S1A, DECISION_LOG D-S1A-2).
// A browser-side filter only: it limits which origins the viewer's browser contacts. It is
// not a privacy boundary (the approved host still sees the viewer's IP and the object key)
// and it cannot see redirects. Controlled staging and server-side fetch policy: M02-S4 / M04.
// Keep this file free of imports and non-erasable TypeScript: tests run it with `node --test`.

/** Exact hostnames per provider id (providers.toml key). No wildcard or suffix rules. */
export const THUMBNAIL_HOSTS: Readonly<Record<string, readonly string[]>> = {
  // Verified 2026-12-08: fixture thumbnail/preview hrefs are direct S3 objects
  // (200 image/jpeg, no redirect). Also listed in providers.toml asset_hosts.
  earth_search: ["e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com"],
  // copernicus: none. Its thumbnail href (catalogue.dataspace.copernicus.eu/odata/.../$value)
  // 301-redirects to download.dataspace.copernicus.eu; a client cannot constrain redirects.
};

/** Returns the normalised URL if `href` may be loaded for `providerId`, otherwise null. */
export function approvedThumbnailUrl(providerId: string, href: string): string | null {
  const hosts = Object.hasOwn(THUMBNAIL_HOSTS, providerId) ? THUMBNAIL_HOSTS[providerId] : undefined;
  if (!hosts || typeof href !== "string") return null;
  let url: URL;
  try {
    url = new URL(href); // absolute URLs only: no base, so relative or malformed input throws
  } catch {
    return null;
  }
  if (url.protocol !== "https:") return null;
  if (url.username !== "" || url.password !== "") return null;
  if (url.port !== "") return null; // only the default port 443
  if (!hosts.includes(url.hostname)) return null; // exact match; hostname is already lower-cased
  return url.href;
}

interface ThumbnailSource {
  provider_id: string;
  assets: ReadonlyArray<{ href: string; roles: readonly string[] }>;
}

/** First approved thumbnail asset, else overview; or null (show "unavailable"). Thumbnail wins because live
 *  Earth Search lists an `overview` GeoTIFF before the JPEG thumbnail, and a browser cannot show a TIFF. */
export function itemThumbnailUrl(item: ThumbnailSource): string | null {
  for (const role of ["thumbnail", "overview"]) {
    for (const asset of item.assets) {
      if (!asset.roles.includes(role)) continue;
      const url = approvedThumbnailUrl(item.provider_id, asset.href);
      if (url) return url;
    }
  }
  return null;
}
