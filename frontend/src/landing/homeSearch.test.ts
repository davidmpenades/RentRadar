import { describe, expect, it, vi } from "vitest";

import type { SuggestionList } from "../api/municipalities";
import type { PlaceSuggestion } from "../search/placeSearch";
import { createPlaceSearch } from "../search/usePlaceSuggestions";
import { chosenPlace, homePlaceBridge } from "./homeSearch";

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
