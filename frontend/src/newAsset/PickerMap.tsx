import "maplibre-gl/dist/maplibre-gl.css";
import { type GeoJSONSource, type Map as MapLibreMap, type StyleSpecification } from "maplibre-gl";
import { useEffect, useRef, useState } from "react";

import { es } from "../i18n/es";
import { circlesToFeatureCollection } from "../map/circles";
import type { GeoPoint } from "../map/geodesy";
import { loadStyle } from "../map/loadStyle";
import { addCircleLayers, createMap, styleUrl } from "../map/MapView";
import { createSingleClick, SINGLE_CLICK_DELAY_MS } from "../map/singleClick";

const CIRCLES_SOURCE = "circles";
const POINT_SOURCE = "point";
const PICKER_ZOOM = 13;

type PickerMapProps = {
  // El centro del municipio: al cambiar, el mapa salta allí
  center: GeoPoint;
  point: GeoPoint;
  radius: number;
  onPin: (point: GeoPoint) => void;
  onFailed: () => void;
};

const pointData = ({ latitude, longitude }: GeoPoint) => ({
  type: "Feature" as const,
  properties: {},
  geometry: { type: "Point" as const, coordinates: [longitude, latitude] },
});

// El mapa solo afina el punto: todo lo demás del alta funciona sin él
export function PickerMap({ center, point, radius, onPin, onFailed }: PickerMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MapLibreMap | null>(null);
  // Se leen al usarlos: un manejador o un centro nuevos no deben recrear el mapa
  const latest = useRef({ center, onPin, onFailed });
  useEffect(() => {
    latest.current = { center, onPin, onFailed };
  });

  useEffect(() => {
    const container = containerRef.current;
    if (!styleUrl || !container) {
      latest.current.onFailed();
      return;
    }
    const controller = new AbortController();
    let created: MapLibreMap | undefined;
    const singleClick = createSingleClick({
      delayMs: SINGLE_CLICK_DELAY_MS,
      setTimer: (callback, ms) => window.setTimeout(callback, ms),
      clearTimer: (handle) => window.clearTimeout(handle),
      onSingle: (clicked: GeoPoint) => latest.current.onPin(clicked),
    });

    async function start(url: URL, element: HTMLElement) {
      try {
        const style = await loadStyle(url.href, controller.signal);
        if (controller.signal.aborted) return;
        created = createMap(element, style as unknown as StyleSpecification, [url.origin, window.location.origin]);
      } catch {
        if (!controller.signal.aborted) latest.current.onFailed();
        return;
      }
      const next = created;
      next.getCanvas().setAttribute("aria-label", es.newAsset.location.mapLabel);
      next.jumpTo({ center: [latest.current.center.longitude, latest.current.center.latitude], zoom: PICKER_ZOOM });
      next.once("load", () => {
        addCircleLayers(next);
        next.addSource(POINT_SOURCE, { type: "geojson", data: pointData(latest.current.center) });
        next.addLayer({
          id: "point",
          type: "circle",
          source: POINT_SOURCE,
          paint: { "circle-radius": 8, "circle-color": "#9a4505", "circle-stroke-color": "#ffffff", "circle-stroke-width": 3 },
        });
        next.on("click", (event) => singleClick.click({ latitude: event.lngLat.lat, longitude: event.lngLat.lng }));
        setMap(next);
      });
    }
    void start(styleUrl, container);

    return () => {
      controller.abort();
      singleClick.cancel();
      created?.remove();
      setMap(null);
    };
  }, []);

  useEffect(() => {
    map?.jumpTo({ center: [center.longitude, center.latitude], zoom: PICKER_ZOOM });
  }, [map, center.latitude, center.longitude]);

  useEffect(() => {
    map?.getSource<GeoJSONSource>(POINT_SOURCE)?.setData(pointData(point));
    map?.getSource<GeoJSONSource>(CIRCLES_SOURCE)?.setData(
      circlesToFeatureCollection([{ key: "picker", latitude: point.latitude, longitude: point.longitude, radius }]),
    );
  }, [map, point, radius]);

  const pinCenter = () => {
    const at = map?.getCenter();
    if (at) onPin({ latitude: at.lat, longitude: at.lng });
  };

  return (
    <div className="grid gap-2">
      <div className="relative h-72 overflow-hidden rounded-xl border border-line-strong">
        <div ref={containerRef} data-inline-map="" className="h-full w-full" />
        {/* La cruz marca dónde caerá el punto con el botón; el lector usa el botón */}
        <div aria-hidden="true" className="pointer-events-none absolute top-1/2 left-1/2 size-8 -translate-x-1/2 -translate-y-1/2">
          <span className="absolute top-1/2 left-0 h-0.5 w-full -translate-y-1/2 bg-night" />
          <span className="absolute top-0 left-1/2 h-full w-0.5 -translate-x-1/2 bg-night" />
        </div>
      </div>
      <button type="button" aria-disabled={map === null} onClick={pinCenter} className="btn btn-secondary justify-self-start">
        {es.newAsset.location.pin}
      </button>
    </div>
  );
}
