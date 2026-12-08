import maplibregl from "maplibre-gl";
import { fetchTileWithRetry } from "./tileRetry";

// Our tile endpoint sheds load with 503 + Retry-After when the tiler is busy (M02-S4). Two
// synchronized maps double the tile fan-out, so tiles are fetched through this protocol, which
// waits and retries a shed tile instead of leaving a hole (D-M05-6). Same-origin only.
export const TILE_PROTOCOL = "bso-tile";
let registered = false;
export function registerTileProtocol(): void {
  if (registered) return;
  registered = true;
  maplibregl.addProtocol(TILE_PROTOCOL, async (params, abort) => ({
    data: await fetchTileWithRetry(params.url.replace(`${TILE_PROTOCOL}://`, `${window.location.origin}/`), abort.signal),
  }));
}

/** Tile template for a processing experiment, served by our API through the retrying protocol. */
export function experimentTileUrl(experimentId: string): string {
  return `${TILE_PROTOCOL}://api/v1/processing-experiments/${encodeURIComponent(experimentId)}/tiles/{z}/{x}/{y}.png`;
}
