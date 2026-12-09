import { describe, expect, it, vi } from "vitest";

import { INITIAL_PLACE_STATE, type PlaceSuggestion } from "../search/placeSearch";
import { createPlaceSearch } from "../search/usePlaceSuggestions";
import { arrivalOnPlaceEvent, arrivalOnReady } from "./arrivalStart";

const place: PlaceSuggestion = {
  ine_code: "46250",
  name: "València",
  province: "Valencia",
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
};

describe("arrivalOnReady: qué hace el mapa al terminar de cargar", () => {
  it("con lugar pendiente se centra en él y no pide bienes: los pedirá el fin del movimiento", () => {
    expect(arrivalOnReady(place).action).toEqual({ kind: "center", place });
  });

  it("sin lugar pendiente pide los bienes de la vista inicial", () => {
    expect(arrivalOnReady(null).action).toEqual({ kind: "requestNow" });
  });

  it("el lugar se aplica una vez: la siguiente carga, tras «Reintentar», ya no lo tiene", () => {
    const first = arrivalOnReady(place);
    expect(first.pending).toBeNull();
    expect(arrivalOnReady(first.pending).action).toEqual({ kind: "requestNow" });
  });

  it("no pide bienes en ninguna carga que centre: una sola petición en total", () => {
    const loads = [place, arrivalOnReady(place).pending].map((pending) => arrivalOnReady(pending).action.kind);
    expect(loads.filter((kind) => kind === "requestNow")).toHaveLength(1);
  });
});

describe("arrivalOnPlaceEvent: qué descarta el lugar pendiente antes de que cargue el mapa", () => {
  it("editar el campo descarta el lugar: editar descarta", () => {
    expect(arrivalOnPlaceEvent(place, { type: "edited", raw: "Valenc" })).toBeNull();
  });

  it("«Borrar lugar» descarta el lugar", () => {
    expect(arrivalOnPlaceEvent(place, { type: "clear" })).toBeNull();
  });

  it.each([{ type: "close" }, { type: "arrowDown" }, { type: "arrowUp" }, { type: "retry" }, { type: "enter" }] as const)(
    "el evento %j lo conserva",
    (event) => {
      expect(arrivalOnPlaceEvent(place, event)).toBe(place);
    },
  );

  it("sin lugar pendiente no inventa uno", () => {
    expect(arrivalOnPlaceEvent(null, { type: "edited", raw: "x" })).toBeNull();
    expect(arrivalOnPlaceEvent(null, { type: "close" })).toBeNull();
  });
});

describe("createPlaceSearch con estado inicial", () => {
  const options = () => ({
    isMapReady: () => true,
    onCenter: vi.fn(),
    fetchSuggestions: () => new Promise<never>(() => {}),
    setTimer: () => 0,
    clearTimer: () => {},
    logError: () => {},
  });

  it("sin estado inicial arranca vacío, como siempre", () => {
    expect(createPlaceSearch(options()).getState()).toBe(INITIAL_PLACE_STATE);
  });

  it("con estado inicial arranca en él", () => {
    const initialState = { ...INITIAL_PLACE_STATE, text: "València", chosen: true };
    expect(createPlaceSearch({ ...options(), initialState }).getState()).toBe(initialState);
  });
});
