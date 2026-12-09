import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { registerTileProtocol } from "./tileProtocol";

registerTileProtocol();

export interface RasterLayer {
  id: string;
  tileUrl: string;
  opacity: number;
  label: string;
}

export interface AnnotationFeature {
  id: string;
  geometry_geojson: string;
  description: string;
  epistemic_class: string;
  annotation_type: string;
}

interface Props {
  center?: [number, number];
  zoom?: number;
  layers?: RasterLayer[];
  aoiGeojson?: string | null;
  annotations?: AnnotationFeature[];
  interactive?: boolean;
  height?: number;
  /** Any click on the map (pixel inspection); an annotation under it still opens its popup. */
  onMapClick?: (lngLat: { lng: number; lat: number }) => void;
  /** Synchronized views: the shared camera, and the callback when the user moves this map. */
  view?: MapView | null;
  onViewChange?: (view: MapView) => void;
}

export interface MapView { center: [number, number]; zoom: number }

const EPISTEMIC_COLORS: Record<string, string> = {
  EMPIRICAL:   "#1D4ED8",
  INFERRED:    "#7C3AED",
  SITUATED:    "#0F766E",
  SPECULATIVE: "#B45309",
};

function syncLayers(map: maplibregl.Map, layers: RasterLayer[], added: Set<string>) {
  if (!map.isStyleLoaded()) return;

  const wanted = new Set(layers.map((l) => l.id));

  for (const id of added) {
    if (!wanted.has(id)) {
      if (map.getLayer(id)) map.removeLayer(id);
      if (map.getSource(id)) map.removeSource(id);
      added.delete(id);
    }
  }

  for (const layer of layers) {
    if (!added.has(layer.id)) {
      map.addSource(layer.id, { type: "raster", tiles: [layer.tileUrl], tileSize: 256 });
      map.addLayer({ id: layer.id, type: "raster", source: layer.id, paint: { "raster-opacity": layer.opacity } });
      added.add(layer.id);
    } else {
      map.setPaintProperty(layer.id, "raster-opacity", layer.opacity);
    }
  }
}

function bboxFromCoords(geojson: string): [[number, number], [number, number]] | null {
  try {
    const geom = JSON.parse(geojson);
    const coords = (geom.type === "Feature" ? geom.geometry : geom).coordinates;
    if (!coords) return null;
    const lons: number[] = [], lats: number[] = [];
    function ex(c: unknown): void {
      if (!Array.isArray(c)) return;
      if (typeof c[0] === "number") { lons.push(c[0] as number); lats.push(c[1] as number); }
      else c.forEach(ex);
    }
    ex(coords);
    if (!lons.length) return null;
    return [[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]];
  } catch { return null; }
}

function addAoiBoundary(map: maplibregl.Map, geojson: string) {
  if (!map.isStyleLoaded()) return;

  let parsed: unknown;
  try { parsed = JSON.parse(geojson); } catch { return; }

  const data = { type: "Feature" as const, geometry: parsed as GeoJSON.Geometry, properties: {} };

  if (map.getSource("aoi")) {
    (map.getSource("aoi") as maplibregl.GeoJSONSource).setData(data);
    return;
  }

  map.addSource("aoi", { type: "geojson", data });
  map.addLayer({ id: "aoi-fill",    type: "fill",   source: "aoi", paint: { "fill-color": "#1D4ED8", "fill-opacity": 0.08 } });
  map.addLayer({ id: "aoi-outline", type: "line",   source: "aoi", paint: { "line-color": "#1D4ED8", "line-width": 2, "line-dasharray": [4, 2] } });
}

function textElement(tag: string, className: string, text: string): HTMLElement {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
}

// Annotation fields are contributor-controlled: text nodes only, never an HTML string (C5).
// Regression test: tests/e2e/security.spec.ts clicks the real map.
function annotationPopupContent(props: Record<string, unknown>): HTMLElement {
  const asText = (v: unknown) => (typeof v === "string" ? v : v == null ? "" : String(v));
  const root = document.createElement("div");
  root.className = "annotation-popup";
  root.append(
    textElement("strong", "annotation-popup__type", asText(props.annotation_type)),
    textElement("span", "annotation-popup__class", asText(props.epistemic_class)),
  );
  const description = asText(props.description);
  root.append(
    description.trim()
      ? textElement("p", "annotation-popup__description", description)
      : textElement("p", "annotation-popup__description annotation-popup__description--empty", "No description provided"),
  );
  return root;
}

function addAnnotationLayer(map: maplibregl.Map, annotations: AnnotationFeature[]) {
  if (!map.isStyleLoaded()) return;

  // Remove old annotation layers/source
  if (map.getLayer("annotations-fill"))    map.removeLayer("annotations-fill");
  if (map.getLayer("annotations-outline")) map.removeLayer("annotations-outline");
  if (map.getSource("annotations"))        map.removeSource("annotations");

  const features: GeoJSON.Feature[] = [];
  for (const ann of annotations) {
    if (!ann.geometry_geojson) continue;
    try {
      const geom = JSON.parse(ann.geometry_geojson) as GeoJSON.Geometry;
      features.push({
        type: "Feature",
        geometry: geom,
        properties: {
          id: ann.id,
          description: ann.description,
          epistemic_class: ann.epistemic_class,
          annotation_type: ann.annotation_type,
          color: EPISTEMIC_COLORS[ann.epistemic_class] ?? "#6B7280",
        },
      });
    } catch { /* skip malformed */ }
  }

  if (features.length === 0) return;

  map.addSource("annotations", { type: "geojson", data: { type: "FeatureCollection", features } });
  map.addLayer({
    id: "annotations-fill",
    type: "fill",
    source: "annotations",
    paint: { "fill-color": ["get", "color"], "fill-opacity": 0.18 },
  });
  map.addLayer({
    id: "annotations-outline",
    type: "line",
    source: "annotations",
    paint: { "line-color": ["get", "color"], "line-width": 1.5 },
  });
}

export function InvestigationMap({
  center = [77.6478, 12.9153],
  zoom = 12,
  layers = [],
  aoiGeojson,
  annotations = [],
  interactive = true,
  height,
  onMapClick,
  view,
  onViewChange,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const addedLayers = useRef<Set<string>>(new Set());
  const layersRef = useRef(layers);
  layersRef.current = layers;
  const aoiRef = useRef(aoiGeojson);
  aoiRef.current = aoiGeojson;
  const annotationsRef = useRef(annotations);
  annotationsRef.current = annotations;
  const clickRef = useRef(onMapClick);
  clickRef.current = onMapClick;
  const viewChangeRef = useRef(onViewChange);
  viewChangeRef.current = onViewChange;

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: {
        version: 8,
        sources: {
          "osm-tiles": {
            type: "raster",
            tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            tileSize: 256,
            attribution: "© OpenStreetMap contributors",
          },
        },
        layers: [{ id: "osm", type: "raster", source: "osm-tiles" }],
      },
      center,
      zoom,
      interactive,
      // Our own tile endpoint (private investigations) is same-origin, so the browser sends the
      // HttpOnly session cookie itself; no credential is handed to MapLibre or any other host.
    });
    mapRef.current = map;

    if (interactive) {
      map.addControl(new maplibregl.NavigationControl(), "top-right");
      map.addControl(new maplibregl.ScaleControl(), "bottom-left");
    }

    // Registered once per map: addAnnotationLayer runs again on every annotations change,
    // and per-call registration stacked duplicate popups.
    // Not layer-scoped listeners: the annotation layer may not exist yet (or at all).
    const annotationAt = (point: maplibregl.Point) =>
      map.getLayer("annotations-fill") ? map.queryRenderedFeatures(point, { layers: ["annotations-fill"] })[0] : undefined;
    map.on("click", (e) => {
      const props = annotationAt(e.point)?.properties;
      clickRef.current?.({ lng: e.lngLat.lng, lat: e.lngLat.lat });  // inspection also under an annotation
      if (!props) return;
      new maplibregl.Popup()
        .setLngLat(e.lngLat)
        .setDOMContent(annotationPopupContent(props))
        .addTo(map);
    });
    map.on("moveend", (e) => {
      if (!(e as { originalEvent?: unknown }).originalEvent) return;  // our own jumpTo: do not echo
      const c = map.getCenter();
      viewChangeRef.current?.({ center: [c.lng, c.lat], zoom: map.getZoom() });
    });
    map.on("mousemove", (e) => {
      map.getCanvas().style.cursor = annotationAt(e.point) ? "pointer" : "";
    });

    map.on("load", () => {
      syncLayers(map, layersRef.current, addedLayers.current);
      if (aoiRef.current) {
        const bounds = bboxFromCoords(aoiRef.current);
        if (bounds) map.fitBounds(bounds, { padding: 40, animate: false });
        addAoiBoundary(map, aoiRef.current);
      }
      if (annotationsRef.current.length > 0) addAnnotationLayer(map, annotationsRef.current);
    });

    return () => {
      map.remove();
      mapRef.current = null;
      addedLayers.current.clear();
    };
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (mapRef.current) syncLayers(mapRef.current, layers, addedLayers.current);
  }, [layers]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !view) return;
    const c = map.getCenter();
    if (Math.abs(c.lng - view.center[0]) > 1e-9 || Math.abs(c.lat - view.center[1]) > 1e-9 || map.getZoom() !== view.zoom) {
      map.jumpTo({ center: view.center, zoom: view.zoom });
    }
  }, [view]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;
    if (aoiGeojson) {
      addAoiBoundary(map, aoiGeojson);
      const bounds = bboxFromCoords(aoiGeojson);
      if (bounds) map.fitBounds(bounds, { padding: 24, animate: false });
    }
  }, [aoiGeojson]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;
    addAnnotationLayer(map, annotations);
  }, [annotations]);

  return (
    <>
      <div
        ref={containerRef}
        className="map-container"
        aria-label="Investigation area map"
        style={height ? { height } : undefined}
      />
      {interactive && (
        <p className="map-provenance-notice">
          Base layer: OpenStreetMap. Raster analysis layers require TiTiler (profile: tiler) with
          processed COG outputs accessible to the container.
          {aoiGeojson && " AOI boundary shown. "}
          {annotations.length > 0 && `${annotations.filter(a => a.geometry_geojson).length} spatial annotation(s) shown.`}
        </p>
      )}
    </>
  );
}
