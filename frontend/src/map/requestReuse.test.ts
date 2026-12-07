import { describe, expect, it } from "vitest";

import type { RequestState } from "../state/viewState";
import type { VisibleBounds } from "./requestBox";
import { assetsRequestKey, canReuseLoaded } from "./requestReuse";

const BOUNDS: VisibleBounds = { south: 39.4, west: -0.45, north: 39.55, east: -0.3 };
const LOADED: RequestState = {
  kind: "loaded",
  list: { results: [], incomplete: false },
  visibleBounds: BOUNDS,
};

describe("assetsRequestKey", () => {
  it("es el cuadro pedido más los filtros", () => {
    expect(assetsRequestKey(BOUNDS, {})).toBe("south=39.35&west=-0.50&north=39.60&east=-0.25");
    expect(assetsRequestKey(BOUNDS, { category: "kayak", q: "doble" })).toBe(
      "south=39.35&west=-0.50&north=39.60&east=-0.25&category=kayak&q=doble",
    );
  });

  it("dos zonas visibles distintas que piden el mismo cuadro dan la misma clave", () => {
    const moved = { south: 39.41, west: -0.44, north: 39.54, east: -0.31 };
    expect(assetsRequestKey(moved, {})).toBe(assetsRequestKey(BOUNDS, {}));
  });

  it("otro cuadro u otros filtros dan otra clave", () => {
    const farther = { south: 39.5, west: -0.45, north: 39.65, east: -0.3 };
    expect(assetsRequestKey(farther, {})).not.toBe(assetsRequestKey(BOUNDS, {}));
    expect(assetsRequestKey(BOUNDS, { category: "kayak" })).not.toBe(assetsRequestKey(BOUNDS, {}));
  });

  it("es null si la zona no se puede pedir: demasiado grande o fuera de rango", () => {
    expect(assetsRequestKey({ south: 30, west: -10, north: 45, east: 5 }, {})).toBeNull();
    expect(assetsRequestKey({ south: 80, west: 0, north: 89, east: 1 }, {})).toBeNull();
    expect(assetsRequestKey({ south: Number.NaN, west: 0, north: 1, east: 1 }, {})).toBeNull();
  });
});

describe("canReuseLoaded", () => {
  const key = assetsRequestKey(BOUNDS, {});

  it("reutiliza una respuesta cargada con la misma clave", () => {
    expect(canReuseLoaded(LOADED, key, key)).toBe(true);
  });

  it("no reutiliza si la clave nueva es otra", () => {
    expect(canReuseLoaded(LOADED, key, "south=0.00&west=0.00&north=1.00&east=1.00")).toBe(false);
  });

  it.each<[string, RequestState]>([
    ["cargando", { kind: "loading", previous: null }],
    ["cargando con una respuesta anterior", { kind: "loading", previous: { kind: "loaded", list: { results: [], incomplete: false }, visibleBounds: BOUNDS } }],
    ["sin pedir por zona grande", { kind: "notRequested", reason: "tooLarge" }],
    ["con fallo", { kind: "failed", failure: "network" }],
  ])("no reutiliza si la petición está %s", (_name, request) => {
    expect(canReuseLoaded(request, key, key)).toBe(false);
  });

  it("no reutiliza con una clave nueva null ni con una clave anterior null", () => {
    expect(canReuseLoaded(LOADED, key, null)).toBe(false);
    expect(canReuseLoaded(LOADED, null, null)).toBe(false);
    expect(canReuseLoaded(LOADED, null, key)).toBe(false);
  });
});
