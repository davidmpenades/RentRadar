import { describe, expect, it, vi } from "vitest";

import type { SuggestionList } from "../api/municipalities";
import { INITIAL_PLACE_STATE, placeEnterTarget, type PlaceSearchState, type PlaceSuggestion } from "../search/placeSearch";
import { createPlaceSearch } from "../search/usePlaceSuggestions";
import { chosenPlace, homePlaceBridge, placeWarningAfter, searchSubmission } from "./homeSearch";

const valencia: PlaceSuggestion = {
  ine_code: "46250",
  name: "València",
  province: "Valencia",
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
};
const alcantara: PlaceSuggestion = { ...valencia, ine_code: "10004", name: "Valencia de Alcántara", province: "Cáceres" };
const LIST: SuggestionList = { results: [valencia, alcantara], attribution: "Obra derivada de NGMEP CC-BY 4.0 ign.es" };

const settle = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

// Un controlador como el de la página de inicio: temporizadores a mano y una red que responde al momento
function setup() {
  const timers: Array<() => void> = [];
  const remembered: { value: PlaceSuggestion | null } = { value: null };
  const remember = vi.fn((place: PlaceSuggestion) => {
    remembered.value = place;
  });
  const controller = createPlaceSearch({
    ...homePlaceBridge(remember),
    fetchSuggestions: () => Promise.resolve(LIST),
    setTimer: (callback) => timers.push(callback),
    clearTimer: () => {},
    logError: () => {},
  });
  // Vence el temporizador de la petición y llega la respuesta
  const flush = async () => {
    timers.splice(0).forEach((callback) => callback());
    await settle();
  };
  const type = async (raw: string) => {
    controller.dispatch({ type: "edited", raw });
    await flush();
  };
  return { controller, remember, remembered, type, flush };
}

describe("elegir un municipio en la página de inicio", () => {
  it("elegir con un clic da el lugar elegido y nunca el estado «mapa no disponible»", async () => {
    const { controller, remember, remembered, type } = setup();
    await type("va");
    controller.dispatch({ type: "choose", index: 1 });
    const state = controller.getState();
    expect(state.phase).not.toBe("mapUnavailable");
    expect(state).toMatchObject({ text: "Valencia de Alcántara", chosen: true, open: false });
    expect(remember).toHaveBeenCalledTimes(1);
    expect(chosenPlace(state, remembered.value)).toEqual(alcantara);
  });

  it("elegir con Intro sobre la opción activa da el lugar elegido", async () => {
    const { controller, remembered, type } = setup();
    await type("va");
    controller.dispatch({ type: "arrowDown" });
    controller.dispatch({ type: "enter" });
    const state = controller.getState();
    expect(state.phase).not.toBe("mapUnavailable");
    expect(chosenPlace(state, remembered.value)).toEqual(valencia);
  });

  it("Intro con la petición pendiente elige al llegar la respuesta, también sin mapa", async () => {
    const { controller, remembered, flush } = setup();
    controller.dispatch({ type: "edited", raw: "va" });
    controller.dispatch({ type: "enter" });
    await flush();
    const state = controller.getState();
    expect(state.phase).not.toBe("mapUnavailable");
    expect(chosenPlace(state, remembered.value)).toEqual(valencia);
  });

  it("editar el campo después de elegir descarta el lugar", async () => {
    const { controller, remembered, type } = setup();
    await type("va");
    controller.dispatch({ type: "choose", index: 0 });
    controller.dispatch({ type: "edited", raw: "Valenc" });
    expect(chosenPlace(controller.getState(), remembered.value)).toBeNull();
  });

  it.each([
    ["«Borrar lugar»", { type: "clear" } as const],
    ["borrar el texto", { type: "edited", raw: "" } as const],
  ])("%s descarta el lugar", async (_name, event) => {
    const { controller, remembered, type } = setup();
    await type("va");
    controller.dispatch({ type: "choose", index: 0 });
    controller.dispatch(event);
    expect(chosenPlace(controller.getState(), remembered.value)).toBeNull();
  });

  it("sin haber elegido nada no hay lugar, aunque haya uno recordado de antes", async () => {
    const { controller, type } = setup();
    await type("va");
    expect(chosenPlace(controller.getState(), valencia)).toBeNull();
  });
});

const placeState = (overrides: Partial<PlaceSearchState> = {}): PlaceSearchState => ({ ...INITIAL_PLACE_STATE, ...overrides });
const NO_FILTERS = { category: null, text: "" };
const CHOSEN = placeState({ text: "València", chosen: true });

describe("searchSubmission: qué viaja al pulsar «Buscar»", () => {
  it("sin nada puesto va al mapa sin nada", () => {
    expect(searchSubmission({ filters: NO_FILTERS, placeState: placeState(), remembered: null })).toEqual({ kind: "go", search: {} });
  });

  it("el texto viaja recortado por los extremos", () => {
    const result = searchSubmission({ filters: { category: null, text: "  kayak doble " }, placeState: placeState(), remembered: null });
    expect(result).toEqual({ kind: "go", search: { text: "kayak doble" } });
  });

  it.each(["", "   ", " \u00a0 "])("un texto vacío o de solo espacios (%j) no viaja", (text) => {
    const result = searchSubmission({ filters: { category: "ski", text }, placeState: placeState(), remembered: null });
    expect(result).toEqual({ kind: "go", search: { category: "ski" } });
  });

  it("la categoría activa viaja", () => {
    const result = searchSubmission({ filters: { category: "kayak", text: "" }, placeState: placeState(), remembered: null });
    expect(result).toEqual({ kind: "go", search: { category: "kayak" } });
  });

  it("el lugar elegido viaja entero", () => {
    expect(searchSubmission({ filters: NO_FILTERS, placeState: CHOSEN, remembered: valencia })).toEqual({
      kind: "go",
      search: { place: valencia },
    });
  });

  it("con las tres cosas puestas viajan las tres", () => {
    const result = searchSubmission({ filters: { category: "kayak", text: " kayak " }, placeState: CHOSEN, remembered: valencia });
    expect(result).toEqual({ kind: "go", search: { text: "kayak", category: "kayak", place: valencia } });
  });

  it("un texto en «¿Dónde?» sin elegir de la lista bloquea la navegación", () => {
    const result = searchSubmission({ filters: NO_FILTERS, placeState: placeState({ text: "Valen" }), remembered: null });
    expect(result).toEqual({ kind: "chooseFromList" });
  });

  it("bloquea también con el texto y la categoría puestos", () => {
    const result = searchSubmission({
      filters: { category: "kayak", text: "kayak" },
      placeState: placeState({ text: "Valen" }),
      remembered: null,
    });
    expect(result).toEqual({ kind: "chooseFromList" });
  });

  it("bloquea aunque quede recordado un lugar de antes: editar el campo lo descartó", () => {
    const result = searchSubmission({ filters: NO_FILTERS, placeState: placeState({ text: "Valenc" }), remembered: valencia });
    expect(result).toEqual({ kind: "chooseFromList" });
  });

  it.each(["", "   "])("el campo «¿Dónde?» vacío o de solo espacios (%j) no bloquea y no pone lugar", (text) => {
    const result = searchSubmission({ filters: NO_FILTERS, placeState: placeState({ text }), remembered: valencia });
    expect(result).toEqual({ kind: "go", search: {} });
  });
});

describe("placeWarningAfter: cuándo se quita el aviso", () => {
  it("editar el campo lo quita", () => {
    expect(placeWarningAfter(true, { type: "edited", raw: "Va" })).toBe(false);
  });

  it("«Borrar lugar» lo quita", () => {
    expect(placeWarningAfter(true, { type: "clear" })).toBe(false);
  });

  it.each([{ type: "close" }, { type: "arrowDown" }, { type: "arrowUp" }, { type: "retry" }, { type: "enter" }] as const)(
    "el evento %j no lo quita",
    (event) => {
      expect(placeWarningAfter(true, event)).toBe(true);
    },
  );

  it("sin aviso, ningún evento lo pone", () => {
    expect(placeWarningAfter(false, { type: "edited", raw: "Va" })).toBe(false);
    expect(placeWarningAfter(false, { type: "arrowDown" })).toBe(false);
  });
});

describe("placeEnterTarget: a dónde va Intro en «¿Dónde?»", () => {
  it("con la lista abierta, elige en la lista", () => {
    expect(placeEnterTarget(placeState({ open: true, phase: "results" }))).toBe("list");
  });

  it("con una petición pendiente, también elige en la lista", () => {
    expect(placeEnterTarget(placeState({ text: "va", open: true, phase: "pending" }))).toBe("list");
  });

  it("con la lista cerrada, envía el formulario", () => {
    expect(placeEnterTarget(placeState())).toBe("form");
    expect(placeEnterTarget(CHOSEN)).toBe("form");
  });
});
