// Bundled editorial / illustrative image (docs/product/ASSET_PROVENANCE.md). Local files only (no hotlinking),
// responsive WebP with explicit dimensions. It is NEVER evidence or an observation of the selected area:
// the "Illustrative image" tag says so on the image itself, and /credits lists every source and licence.
import manifest from "../editorialImages.json";

interface Variant { file: string; width: number; height: number }
interface Entry { alt: string; credit: string; source: string; licence: string; licenceUrl: string; variants: Variant[] }
export const EDITORIAL = (manifest as { images: Record<string, Entry> }).images;
export type EditorialId = keyof typeof manifest.images;

export function EditorialImage({ id, sizes, priority = false, tag = true, style }: {
  id: string; sizes: string; priority?: boolean; tag?: boolean; style?: React.CSSProperties;
}) {
  const e = EDITORIAL[id];
  if (!e) return null;  // an unknown id renders nothing rather than a broken image
  const vs = [...e.variants].sort((a, b) => a.width - b.width);
  const big = vs[vs.length - 1];
  return (
    <div style={{ position: "relative", overflow: "hidden", ...style }}>
      <img src={vs[0].file} srcSet={vs.map((v) => `${v.file} ${v.width}w`).join(", ")} sizes={sizes} width={big.width} height={big.height}
        alt={e.alt} loading={priority ? "eager" : "lazy"} decoding="async" {...(priority ? { fetchPriority: "high" as const } : {})}
        style={{ display: "block", width: "100%", height: "100%", objectFit: "cover" }} />
      {tag && <span style={{ position: "absolute", right: 6, bottom: 6, fontSize: 10, padding: "1px 7px", borderRadius: 999, background: "rgba(245,240,232,0.88)", color: "#1A3A2C" }}>Illustrative image</span>}
    </div>
  );
}
