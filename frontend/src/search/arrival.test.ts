import { describe, expect, it } from "vitest";

import { arrivalFilters, arrivalPlaceState, parseArrival } from "./arrival";
import { CATEGORY_CHIPS } from "./categories";
import { INITIAL_PLACE_STATE } from "./placeSearch";

const place = {
  ine_code: "46250",
  name: "València",
  province: "Valencia",
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
};
const EMPTY = { text: "", category: null, place: null };

describe("parseArrival", () => {
  it("acepta una llegada válida entera", () => {
    expect(parseArrival({ text: "kayak", category: "kayak", place })).toEqual({ text: "kayak", category: "kayak", place });
  });

  it.each([undefined, null, "texto", 42, true, [], [1, 2]])("con %j como llegada, todo vacío", (raw) => {
    expect(parseArrival(raw)).toEqual(EMPTY);
  });

  it("una llegada sin piezas deja todo vacío", () => {
    expect(parseArrival({})).toEqual(EMPTY);
  });

  describe("texto", () => {
    it("vale con 64 puntos de código, aunque sean más de 64 unidades", () => {
      const text = "😀".repeat(64);
      expect(parseArrival({ text }).text).toBe(text);
    });

    it.each([
      ["65 puntos de código", "a".repeat(65)],
      ["un número", 5],
      ["null", null],
      ["un objeto", { a: 1 }],
    ])("con %s queda vacío", (_name, text) => {
      expect(parseArrival({ text }).text).toBe("");
    });
  });

  describe("categoría", () => {
    it.each(CATEGORY_CHIPS)("acepta %s", (category) => {
      expect(parseArrival({ category }).category).toBe(category);
    });

    it.each([
      ["desconocida", "cohete"],
      ["en mayúsculas", "SKI"],
      ["un número", 3],
      ["vacía", ""],
    ])("con una categoría %s queda sin categoría", (_name, category) => {
      expect(parseArrival({ category }).category).toBeNull();
    });
  });

  describe("lugar", () => {
    it.each([
      ["sin superficie", { ...place, area_hectares: undefined }],
      ["con superficie 0", { ...place, area_hectares: 0 }],
      ["con superficie negativa", { ...place, area_hectares: -5 }],
      ["con superficie infinita", { ...place, area_hectares: Infinity }],
      ["con latitud fuera de rango", { ...place, latitude: 91 }],
      ["con longitud fuera de rango", { ...place, longitude: -181 }],
      ["con latitud NaN", { ...place, latitude: NaN }],
      ["con un campo de tipo erróneo", { ...place, name: 7 }],
      ["con el nombre vacío", { ...place, name: "" }],
      ["con una clave de más", { ...place, extra: true }],
      ["que no es un objeto", "València"],
    ])("%s queda sin lugar", (_name, bad) => {
      expect(parseArrival({ place: bad }).place).toBeNull();
    });
  });

  describe("independencia de piezas", () => {
    it("una categoría desconocida conserva el texto y el lugar", () => {
      expect(parseArrival({ text: "kayak", category: "cohete", place })).toEqual({ text: "kayak", category: null, place });
    });

    it("un texto inválido conserva la categoría y el lugar", () => {
      expect(parseArrival({ text: "a".repeat(65), category: "ski", place })).toEqual({ text: "", category: "ski", place });
    });

    it("un lugar inválido conserva el texto y la categoría", () => {
      expect(parseArrival({ text: "kayak", category: "ski", place: { ...place, area_hectares: 0 } })).toEqual({
        text: "kayak",
        category: "ski",
        place: null,
      });
    });

    it("con las tres piezas inválidas, todo vacío", () => {
      expect(parseArrival({ text: 1, category: "x", place: {} })).toEqual(EMPTY);
    });
  });
});

describe("arrivalFilters", () => {
  it("son el texto y la categoría de la llegada", () => {
    expect(arrivalFilters({ text: "kayak", category: "ski", place })).toEqual({ text: "kayak", category: "ski" });
  });

  it("sin nada puesto, los filtros están vacíos", () => {
    expect(arrivalFilters(EMPTY)).toEqual({ text: "", category: null });
  });
});

describe("arrivalPlaceState", () => {
  it("con lugar, el campo enseña su nombre, elegido y con la lista cerrada", () => {
    expect(arrivalPlaceState({ text: "", category: null, place })).toEqual({
      ...INITIAL_PLACE_STATE,
      text: "València",
      chosen: true,
    });
    expect(arrivalPlaceState({ text: "", category: null, place }).open).toBe(false);
  });

  it("sin lugar, el estado inicial de siempre", () => {
    expect(arrivalPlaceState(EMPTY)).toBe(INITIAL_PLACE_STATE);
  });
});
