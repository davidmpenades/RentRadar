import { EARTH_RADIUS_METERS } from "./geodesy";
import { requestBox, type VisibleBounds } from "./requestBox";

export type Rect = { left: number; top: number; right: number; bottom: number };

export type MapSize = { width: number; height: number };

export type CenteringPlace = { latitude: number; longitude: number; area_hectares: number };

export type FreeZoneRects = {
  // Todos en píxeles de la ventana; la zona libre sale en píxeles del contenedor del mapa
  map: Rect;
  layout: "narrow" | "wide";
  attribution: Rect | null;
  zoom: Rect | null;
  // Solo el panel desplegado cuenta; plegado o ausente, null
  panel: Rect | null;
};

const MAX_CENTERING_ZOOM = 14;
const MIN_ZOOM = 0;
const MAX_ZOOM = 22;
const ZOOM_TOLERANCE = 0.01;
const CIRCLE_MARGIN_PX = 8;
const WORLD_BASE_PX = 512;
const EQUATOR_METERS = 2 * Math.PI * EARTH_RADIUS_METERS;

const toRadians = (degrees: number) => (degrees * Math.PI) / 180;
const clamp = (value: number, low: number, high: number) => Math.min(Math.max(value, low), high);
const worldSize = (zoom: number) => WORLD_BASE_PX * 2 ** zoom;

// Radio del círculo con la misma superficie que el municipio
export function municipalityRadiusMeters(areaHectares: number): number {
  return Math.sqrt((areaHectares * 10_000) / Math.PI);
}

// Lo que no tapan ni la atribución, ni el zoom, ni el panel desplegado
export function freeZoneFrom({ map, layout, attribution, zoom, panel }: FreeZoneRects): Rect {
  const width = map.right - map.left;
  const height = map.bottom - map.top;
  const left = layout === "wide" && panel ? panel.right - map.left : 0;
  const bottom = layout === "narrow" && panel ? panel.top - map.top : height;
  return {
    left: clamp(left, 0, width),
    top: clamp(attribution ? attribution.bottom - map.top : 0, 0, height),
    right: clamp(zoom ? zoom.left - map.left : width, 0, width),
    bottom: clamp(bottom, 0, height),
  };
}

function worldPoint(longitude: number, latitude: number, zoom: number) {
  const size = worldSize(zoom);
  const phi = toRadians(clamp(latitude, -89.9, 89.9));
  return {
    x: (size * (longitude + 180)) / 360,
    y: size * (0.5 - Math.log(Math.tan(Math.PI / 4 + phi / 2)) / (2 * Math.PI)),
  };
}

function lngLatAt(x: number, y: number, zoom: number): [number, number] {
  const size = worldSize(zoom);
  const longitude = (x / size) * 360 - 180;
  const latitude = (Math.atan(Math.exp(Math.PI * (1 - (2 * y) / size))) * 360) / Math.PI - 90;
  return [longitude, latitude];
}

// Centro del mapa que deja el municipio en el centro de la zona libre, con el mapa entero de tamaño `size`
function centerFor(place: CenteringPlace, free: Rect, size: MapSize, zoom: number): [number, number] {
  const point = worldPoint(place.longitude, place.latitude, zoom);
  const x = point.x + size.width / 2 - (free.left + free.right) / 2;
  const y = point.y + size.height / 2 - (free.top + free.bottom) / 2;
  return lngLatAt(x, y, zoom);
}

export function viewBounds(center: [number, number], zoom: number, size: MapSize): VisibleBounds {
  const middle = worldPoint(center[0], center[1], zoom);
  const [west, north] = lngLatAt(middle.x - size.width / 2, middle.y - size.height / 2, zoom);
  const [east, south] = lngLatAt(middle.x + size.width / 2, middle.y + size.height / 2, zoom);
  return { south, west, north, east };
}

// El menor zoom con el que lo que se ve cabe en una petición de bienes; se mide sobre el cuadro ya ampliado
function minRequestableZoom(isRequestable: (zoom: number) => boolean): number {
  let low = MIN_ZOOM;
  let high = MAX_ZOOM;
  while (high - low > ZOOM_TOLERANCE) {
    const middle = (low + high) / 2;
    if (isRequestable(middle)) high = middle;
    else low = middle;
  }
  return high;
}

// El círculo del municipio entra entero en la zona libre y, si no cabe, manda que la petición de bienes sea válida
export function centering(
  place: CenteringPlace,
  free: Rect,
  size: MapSize,
): { center: [number, number]; zoom: number } {
  const diameterPx = Math.min(free.right - free.left, free.bottom - free.top) - 2 * CIRCLE_MARGIN_PX;
  const requestableFrom = minRequestableZoom(
    (zoom) => requestBox(viewBounds(centerFor(place, free, size, zoom), zoom, size)).kind === "ok",
  );
  const fitZoom =
    diameterPx > 0
      ? Math.log2(
          (diameterPx * EQUATOR_METERS * Math.cos(toRadians(place.latitude))) /
            (2 * municipalityRadiusMeters(place.area_hectares) * WORLD_BASE_PX),
        )
      : requestableFrom;
  const zoom = Math.max(Math.min(MAX_CENTERING_ZOOM, fitZoom), requestableFrom);
  return { center: centerFor(place, free, size, zoom), zoom };
}
