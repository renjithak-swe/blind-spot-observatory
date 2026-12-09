// Retry for shed tiles (503 + Retry-After); kept free of MapLibre so it is unit-testable.
const MAX_TRIES = 4;
// 1×1 transparent PNG: a 204 (outside the raster) is drawn as nothing, never as a value.
const EMPTY_PNG = Uint8Array.from(atob(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="), (c) => c.charCodeAt(0)).buffer;

const sleep = (ms: number, signal: AbortSignal) => new Promise<void>((resolve, reject) => {
  const t = setTimeout(resolve, ms);
  signal.addEventListener("abort", () => { clearTimeout(t); reject(new DOMException("aborted", "AbortError")); });
});

export async function fetchTileWithRetry(url: string, signal: AbortSignal,
                                         fetcher: typeof fetch = fetch): Promise<ArrayBuffer> {
  for (let attempt = 1; ; attempt++) {
    const r = await fetcher(url, { signal, credentials: "same-origin" });
    if (r.status === 204) return EMPTY_PNG;
    if (r.ok) return r.arrayBuffer();
    // 503: tiler busy (concurrency shed); 429: tile rate limit. Both carry Retry-After.
    if ((r.status !== 503 && r.status !== 429) || attempt >= MAX_TRIES) throw new Error(`tile ${r.status}`);
    const after = Math.min(Number(r.headers.get("Retry-After")) || 1, 15);
    await sleep(after * 1000 * attempt + Math.random() * 250, signal);  // spread the retries
  }
}

