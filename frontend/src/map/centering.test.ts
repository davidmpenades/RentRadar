import { describe, expect, it } from "vitest";

import { EARTH_RADIUS_METERS } from "./geodesy";
import {
  centering,
  freeZoneFrom,
  municipalityRadiusMeters,
  viewBounds,
  type FreeZoneRects,
  type Rect,
} from "./centering";
import { requestBox } from "./requestBox";

const rect = (left: number, top: number, right: number, bottom: number): Rect => ({ left, top, right, bottom });

// Mercator con mundo de 512 · 2^z píxeles, escrito aparte para no probar el código con él mismo
const worldSize = (zoom: number) => 512 * 2 ** zoom;
const project = (longitude: number, latitude: number, zoom: number) => {
  const phi = (latitude * Math.PI) / 180;
  return {
    x: (worldSize(zoom) * (longitude + 180)) / 360,
    y: worldSize(zoom) * (0.5 - Math.log(Math.tan(Math.PI / 4 + phi / 2)) / (2 * Math.PI)),
  };
};
const metersPerPixel = (latitude: number, zoom: number) =>
  (2 * Math.PI * EARTH_RADIUS_METERS * Math.cos((latitude * Math.PI) / 180)) / worldSize(zoom);

const VALENCIA = { latitude: 39.4697, longitude: -0.3774, area_hectares: 13465 };
const SMALL = { latitude: 39.4697, longitude: -0.3774, area_hectares: 5 };
const CACERES = { latitude: 39.4167, longitude: -6.3721, area_hectares: 176_600 };

// Mapa de 375 × 451 con el panel desplegado debajo: la zona libre mide 321 × 256
const PHONE = { width: 375, height: 451 };
const PHONE_FREE = rect(0, 24, 321, 280);

describe("municipalityRadiusMeters", () => {
  it("es el radio del círculo de igual área que la superficie", () => {
    // 13 465 ha = 134,65 km²; r = √(134 650 000 ÷ π) ≈ 6 546,8 m
    expect(municipalityRadiusMeters(13_465)).toBeCloseTo(6546.8, 0);
    expect(Math.PI * municipalityRadiusMeters(100) ** 2).toBeCloseTo(1_000_000, 3);
  });
});

describe("freeZoneFrom", () => {
  const map = (width: number, height: number, left = 0, top = 0) => rect(left, top, left + width, top + height);

  it("375 × 667 con el panel desplegado: de la atribución al zoom y al panel", () => {
    const rects: FreeZoneRects = {
      map: map(375, 451, 0, 216),
      layout: "narrow",
      attribution: rect(50, 220, 214, 240),
      zoom: rect(321, 246, 365, 334),
      panel: rect(0, 452, 375, 667),
    };
    expect(freeZoneFrom(rects)).toEqual(rect(0, 24, 321, 236));
  });

  it("375 × 667 con el panel plegado: el panel no cuenta y llega hasta el borde de abajo", () => {
    const rects: FreeZoneRects = {
      map: map(375, 451, 0, 216),
      layout: "narrow",
      attribution: rect(50, 220, 214, 240),
      zoom: rect(321, 246, 365, 334),
      panel: null,
    };
    expect(freeZoneFrom(rects)).toEqual(rect(0, 24, 321, 451));
  });

  it("667 × 375 con el panel plegado", () => {
    const rects: FreeZoneRects = {
      map: map(667, 211, 0, 164),
      layout: "narrow",
      attribution: rect(50, 168, 214, 188),
      zoom: rect(613, 194, 657, 282),
      panel: null,
    };
    expect(freeZoneFrom(rects)).toEqual(rect(0, 24, 613, 211));
  });

  it("1280 × 800 con el panel desplegado: el panel quita su columna por la izquierda", () => {
    const rects: FreeZoneRects = {
      map: map(1280, 624, 0, 176),
      layout: "wide",
      attribution: rect(50, 180, 214, 200),
      zoom: rect(1226, 206, 1270, 294),
      panel: rect(0, 176, 400, 800),
    };
    expect(freeZoneFrom(rects)).toEqual(rect(400, 24, 1226, 624));
  });

  it("1280 × 800 con el panel plegado: el mapa entero", () => {
    const rects: FreeZoneRects = {
      map: map(1280, 624, 0, 176),
      layout: "wide",
      attribution: rect(50, 180, 214, 200),
      zoom: rect(1226, 206, 1270, 294),
      panel: null,
    };
    expect(freeZoneFrom(rects)).toEqual(rect(0, 24, 1226, 624));
  });

  it("sin atribución ni zoom (mapa sin cargar) usa los bordes del mapa", () => {
    expect(
      freeZoneFrom({ map: map(375, 451, 0, 216), layout: "narrow", attribution: null, zoom: null, panel: null }),
    ).toEqual(rect(0, 0, 375, 451));
  });

  it("el panel de abajo no afecta a la anchura ni el de la izquierda a la altura", () => {
    const narrow = freeZoneFrom({
      map: map(375, 451, 0, 216),
      layout: "narrow",
      attribution: null,
      zoom: null,
      panel: rect(0, 452, 375, 667),
    });
    expect([narrow.left, narrow.right]).toEqual([0, 375]);
    const wide = freeZoneFrom({
      map: map(1280, 624, 0, 176),
      layout: "wide",
      attribution: null,
      zoom: null,
      panel: rect(0, 176, 400, 800),
    });
    expect([wide.top, wide.bottom]).toEqual([0, 624]);
  });

  it("nunca sale del mapa, aunque el panel lo desborde", () => {
    const zone = freeZoneFrom({
      map: map(375, 451, 0, 216),
      layout: "narrow",
      attribution: rect(0, 100, 375, 150),
      zoom: rect(-50, 0, -10, 40),
      panel: rect(0, 100, 375, 667),
    });
    expect(zone.left).toBeGreaterThanOrEqual(0);
    expect(zone.right).toBeLessThanOrEqual(375);
    expect(zone.bottom).toBeGreaterThanOrEqual(0);
  });
});

describe("centering: zoom", () => {
  it("un municipio pequeño se queda en el zoom máximo, 14", () => {
    expect(centering(SMALL, PHONE_FREE, PHONE).zoom).toBe(14);
  });

  it("un municipio mediano deja el diámetro del círculo en D píxeles (±0,5)", () => {
    const { zoom } = centering(VALENCIA, PHONE_FREE, PHONE);
    // D = min(321, 256) − 2 × 8 = 240
    const diameterPx = (2 * municipalityRadiusMeters(VALENCIA.area_hectares)) / metersPerPixel(VALENCIA.latitude, zoom);
    expect(diameterPx).toBeGreaterThan(239.5);
    expect(diameterPx).toBeLessThan(240.5);
    expect(zoom).toBeLessThan(14);
  });

  it("el punto del municipio cae en el centro de la zona libre (±0,5 px)", () => {
    const { center, zoom } = centering(VALENCIA, PHONE_FREE, PHONE);
    const mapCenter = project(center[0], center[1], zoom);
    const place = project(VALENCIA.longitude, VALENCIA.latitude, zoom);
    const screenX = PHONE.width / 2 + (place.x - mapCenter.x);
    const screenY = PHONE.height / 2 + (place.y - mapCenter.y);
    expect(screenX).toBeCloseTo((PHONE_FREE.left + PHONE_FREE.right) / 2, 0);
    expect(screenY).toBeCloseTo((PHONE_FREE.top + PHONE_FREE.bottom) / 2, 0);
  });

  it("con la zona libre desplazada por un panel, el municipio queda en el centro de lo que se ve", () => {
    const wideSize = { width: 1280, height: 624 };
    const free = rect(400, 24, 1226, 624);
    const { center, zoom } = centering(VALENCIA, free, wideSize);
    const mapCenter = project(center[0], center[1], zoom);
    const place = project(VALENCIA.longitude, VALENCIA.latitude, zoom);
    expect(wideSize.width / 2 + (place.x - mapCenter.x)).toBeCloseTo(813, 0);
    expect(wideSize.height / 2 + (place.y - mapCenter.y)).toBeCloseTo(324, 0);
  });

  it("un municipio mayor que Cáceres con una zona libre mínima toma la cota de petición, no el ajuste", () => {
    const size = { width: 1280, height: 624 };
    const tinyFree = rect(600, 300, 700, 400);
    const { center, zoom } = centering(CACERES, tinyFree, size);
    const fit = Math.log2(
      (84 * 2 * Math.PI * EARTH_RADIUS_METERS * Math.cos((CACERES.latitude * Math.PI) / 180)) /
        (2 * municipalityRadiusMeters(CACERES.area_hectares) * 512),
    );
    expect(zoom).toBeGreaterThan(fit + 0.5);
    expect(requestBox(viewBounds(center, zoom, size)).kind).toBe("ok");
  });

  it("con la cota menos 0,01 la petición ya sería demasiado grande", () => {
    const size = { width: 1280, height: 624 };
    const tinyFree = rect(600, 300, 700, 400);
    const { zoom } = centering(CACERES, tinyFree, size);
    // El centro depende del zoom: se recalcula con el zoom un poco menor
    const lessZoom = zoom - 0.01;
    const place = project(CACERES.longitude, CACERES.latitude, lessZoom);
    const worldCenter = { x: place.x + (size.width / 2 - 650), y: place.y + (size.height / 2 - 350) };
    const world = worldSize(lessZoom);
    const longitude = (worldCenter.x / world) * 360 - 180;
    const latitude = (Math.atan(Math.exp(Math.PI * (1 - (2 * worldCenter.y) / world))) * 360) / Math.PI - 90;
    expect(requestBox(viewBounds([longitude, latitude], lessZoom, size)).kind).toBe("tooLarge");
  });

  it("con D ≤ 0 (zona libre más estrecha que los márgenes) usa la cota", () => {
    const size = { width: 1280, height: 624 };
    const narrowFree = rect(600, 0, 610, 624);
    const { center, zoom } = centering(VALENCIA, narrowFree, size);
    expect(Number.isFinite(zoom)).toBe(true);
    expect(requestBox(viewBounds(center, zoom, size)).kind).toBe("ok");
  });

  it("la cota gana al zoom máximo cuando el mapa es tan grande que a 14 la petición sería enorme", () => {
    const size = { width: 100_000, height: 100_000 };
    const free = rect(0, 0, 100_000, 100_000);
    const { center, zoom } = centering(SMALL, free, size);
    expect(zoom).toBeGreaterThan(14);
    expect(requestBox(viewBounds(center, zoom, size)).kind).toBe("ok");
  });

  it("la petición de lo que se ve tras centrar es siempre válida para los municipios y las zonas probados", () => {
    for (const place of [SMALL, VALENCIA, CACERES]) {
      for (const free of [PHONE_FREE, rect(0, 0, 375, 451), rect(0, 24, 321, 120)]) {
        const { center, zoom } = centering(place, free, PHONE);
        expect(requestBox(viewBounds(center, zoom, PHONE)).kind).toBe("ok");
      }
    }
  });
});

describe("viewBounds", () => {
  it("el cuadro visible rodea al centro y mide lo que dice la escala", () => {
    const size = { width: 400, height: 300 };
    const bounds = viewBounds([-0.3774, 39.4697], 10, size);
    expect(bounds.west).toBeLessThan(-0.3774);
    expect(bounds.east).toBeGreaterThan(-0.3774);
    expect(bounds.south).toBeLessThan(39.4697);
    expect(bounds.north).toBeGreaterThan(39.4697);
    const widthMeters =
      ((bounds.east - bounds.west) * Math.PI * EARTH_RADIUS_METERS * Math.cos((39.4697 * Math.PI) / 180)) / 180;
    expect(widthMeters / 400).toBeCloseTo(metersPerPixel(39.4697, 10), 0);
  });
});
