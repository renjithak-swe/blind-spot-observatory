import type { CSSProperties } from "react";

// Honest placeholder where no verified imagery exists for a place (H7). Same box as the image it
// replaces, so layouts keep their shape. Real per-place imagery arrives with controlled delivery (M04).
export function ImageUnavailable({ label, style }: { label: string; style?: CSSProperties }) {
  return (
    <div role="img" aria-label={label} className="image-unavailable" style={style}>
      <span>{label}</span>
    </div>
  );
}
