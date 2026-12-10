/**
 * True-colour picture of one scene, cut to the selected area, so two sensors can be looked at side by side.
 * Display only: rendered by Microsoft Planetary Computer through our API, never evidence.
 */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiBlob } from "../../../shared/api/client";

export function useSceneView(collection: string, itemId: string, aoi: { type: string; coordinates: unknown }) {
  const sensor = collection.startsWith("landsat") ? "landsat" : collection.startsWith("sentinel_1") ? "sentinel1" : "sentinel2";
  const q = useQuery({
    queryKey: ["scene-view", sensor, itemId, aoi],
    queryFn: () => apiBlob("/api/v1/scene-views", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sensor, item_id: itemId, aoi }) }),
    retry: false,
    staleTime: Infinity,
  });
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!q.data) return;
    const next = URL.createObjectURL(q.data.blob);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [q.data]);
  return { url, sensor, isError: q.isError, source: q.data?.headers.get("X-Source-Item") };
}

export function AreaPicture({ collection, itemId, aoi, side, fallback }: { collection: string; itemId: string; aoi: { type: string; coordinates: unknown }; side: string; fallback?: React.ReactNode }) {
  const { url, sensor, isError, source } = useSceneView(collection, itemId, aoi);
  const year = /_(20\d{2})\d{4}/.exec(source ?? itemId)?.[1] ?? "";
  const note: React.CSSProperties = { margin: 0, padding: "6px 14px", fontSize: 11, lineHeight: 1.5 };
  if (isError) return <><p role="status" style={note}>No picture of your area for this scene right now. This says nothing about the place.</p>{fallback}</>;
  if (!url) return <p role="status" style={note}>Loading the picture of your area…</p>;
  return (
    <figure style={{ margin: 0 }}>
      <img src={url} alt={`Observation ${side}: the selected area in ${sensor === "sentinel1" ? "radar" : "true colour"}`} style={{ width: "100%", display: "block", background: "#1A3A2C" }} />
      <figcaption style={note}>
        Rectangle around your area, {sensor === "landsat" ? "30" : "10"} m grid. Blank parts are outside the scene.{" "}
        {sensor === "sentinel1" ? "Radar echo strength (VV), terrain corrected: bright is rough or built, dark is smooth such as calm water. The speckle is normal. Not comparable by eye with the colour pictures." : "True colour, with the same brightness settings for both optical sensors."}{" "}
        Rendered by Microsoft Planetary Computer. {sensor === "landsat" ? "Landsat data courtesy of the U.S. Geological Survey." : `Contains modified Copernicus Sentinel data ${year}.`} Display only, not evidence.
        {source && <span style={{ display: "block", overflowWrap: "anywhere" }}>Picture made from record {source}.</span>}
      </figcaption>
    </figure>
  );
}
