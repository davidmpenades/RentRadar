import { describe, expect, it, vi } from "vitest";

import { ThrottledError, type SuggestionList } from "../api/municipalities";
import { HttpStatusError } from "../api/publicAssets";
import { createPlaceSearch } from "./usePlaceSuggestions";
import type { PlaceSuggestion } from "./placeSearch";

const ATTRIBUTION = "Obra derivada de NGMEP CC-BY 4.0 ign.es";

const suggestion = (name: string, province = "Valencia"): PlaceSuggestion => ({
  ine_code: "46250",
  name,
  province,
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
});

const THREE = [suggestion("València"), suggestion("Valencia de Alcántara", "Cáceres"), suggestion("Valencia de Don Juan", "León")];
const list = (results = THREE): SuggestionList => ({ results, attribution: ATTRIBUTION });

// Reloj a mano: los temporizadores pendientes solo vencen con advance
function createClock() {
  let now = 0;
  let next = 1;
  const timers = new Map<number, { dueAt: number; callback: () => void }>();
  return {
    setTimer(callback: () => void, ms: number): number {
      const handle = next++;
      timers.set(handle, { dueAt: now + ms, callback });
      return handle;
    },
    clearTimer(handle: number): void {
      timers.delete(handle);
    },
    advance(ms: number): void {
      const target = now + ms;
      for (;;) {
        const due = [...timers.entries()].filter(([, timer]) => timer.dueAt <= target).sort(([, a], [, b]) => a.dueAt - b.dueAt)[0];
        if (!due) break;
        timers.delete(due[0]);
        now = due[1].dueAt;
        due[1].callback();
      }
      now = target;
    },
    get pending() {
      return timers.size;
    },
  };
}

type Call = {
  query: string;
  signal: AbortSignal;
  resolve: (value: SuggestionList) => void;
  reject: (error: unknown) => void;
};

// Una red que responde cuando el test lo decide y que respeta la señal, como el fetch real
function createNetwork() {
  const calls: Call[] = [];
  const fetchSuggestions = (query: string, signal: AbortSignal) =>
    new Promise<SuggestionList>((resolve, reject) => {
      calls.push({ query, signal, resolve, reject });
      signal.addEventListener("abort", () => reject(new DOMException("abortado", "AbortError")));
    });
  return { calls, fetchSuggestions };
}

const settle = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

function setup({ mapReady = true } = {}) {
  const clock = createClock();
  const network = createNetwork();
  const onCenter = vi.fn<(suggestion: PlaceSuggestion) => void>();
  const logError = vi.fn<(error: unknown) => void>();
  const ready = { value: mapReady };
  const controller = createPlaceSearch({
    fetchSuggestions: network.fetchSuggestions,
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
    isMapReady: () => ready.value,
    onCenter,
    logError,
  });
  return { clock, network, onCenter, logError, controller, ready };
}

const type = (controller: ReturnType<typeof setup>["controller"], raw: string) => controller.dispatch({ type: "edited", raw });

describe("espera y petición", () => {
  it("a los 299 ms no ha salido ninguna petición y a los 300 sale una", () => {
    const { clock, network, controller } = setup();
    type(controller, "va");
    clock.advance(299);
    expect(network.calls).toHaveLength(0);
    clock.advance(1);
    expect(network.calls.map((call) => call.query)).toEqual(["va"]);
  });

  it("la petición lleva el texto recortado", () => {
    const { clock, network, controller } = setup();
    type(controller, "  La Z  ");
    clock.advance(300);
    expect(network.calls.map((call) => call.query)).toEqual(["La Z"]);
  });

  it("teclear deprisa deja una sola petición, la del último texto", () => {
    const { clock, network, controller } = setup();
    for (const text of ["va", "val", "vale", "valen"]) {
      type(controller, text);
      clock.advance(100);
    }
    expect(network.calls).toHaveLength(0);
    clock.advance(200);
    expect(network.calls.map((call) => call.query)).toEqual(["valen"]);
  });

  it("con menos de 2 caracteres no hay petición y se cancela la espera de la anterior", () => {
    const { clock, network, controller } = setup();
    type(controller, "va");
    type(controller, "v");
    clock.advance(1000);
    expect(network.calls).toHaveLength(0);
    expect(clock.pending).toBe(0);
  });

  it("al escribir otra cosa se aborta la petición en vuelo", () => {
    const { clock, network, controller } = setup();
    type(controller, "va");
    clock.advance(300);
    const first = network.calls[0];
    expect(first?.signal.aborted).toBe(false);
    type(controller, "val");
    expect(first?.signal.aborted).toBe(true);
    clock.advance(300);
    expect(network.calls).toHaveLength(2);
  });
});

describe("respuestas", () => {
  it("una respuesta válida abre la lista con los resultados y la cita", async () => {
    const { clock, network, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    network.calls[0]?.resolve(list());
    await settle();
    expect(controller.getState()).toMatchObject({ phase: "results", open: true, attribution: ATTRIBUTION });
    expect(controller.getState().results).toEqual(THREE);
  });

  it("una respuesta tardía de un texto anterior no cambia el estado", async () => {
    const { clock, network, controller } = setup();
    type(controller, "va");
    clock.advance(300);
    type(controller, "val");
    clock.advance(300);
    expect(network.calls).toHaveLength(2);
    // La primera ya está abortada: su respuesta, aunque llegue, se descarta
    network.calls[0]?.resolve(list([suggestion("Vall")]));
    await settle();
    expect(controller.getState().phase).toBe("pending");
    network.calls[1]?.resolve(list());
    await settle();
    expect(controller.getState().results).toEqual(THREE);
  });

  it("una respuesta que llega después de borrar no reabre nada", async () => {
    const { clock, network, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "clear" });
    expect(network.calls[0]?.signal.aborted).toBe(true);
    network.calls[0]?.resolve(list());
    await settle();
    expect(controller.getState()).toMatchObject({ text: "", phase: "idle", open: false });
  });

  it("una respuesta que llega después de cerrar no reabre la lista", async () => {
    const { clock, network, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "close" });
    expect(network.calls[0]?.signal.aborted).toBe(true);
    network.calls[0]?.resolve(list());
    await settle();
    expect(controller.getState()).toMatchObject({ phase: "idle", open: false, text: "val" });
  });

  it("sin resultados deja el estado «empty»", async () => {
    const { clock, network, controller } = setup();
    type(controller, "zzz");
    clock.advance(300);
    network.calls[0]?.resolve(list([]));
    await settle();
    expect(controller.getState()).toMatchObject({ phase: "empty", open: true });
  });
});

describe("Intro con la petición pendiente", () => {
  it("al llegar la respuesta elige la primera y centra el mapa una sola vez", async () => {
    const { clock, network, onCenter, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "enter" });
    expect(onCenter).not.toHaveBeenCalled();
    network.calls[0]?.resolve(list());
    await settle();
    expect(onCenter).toHaveBeenCalledTimes(1);
    expect(onCenter).toHaveBeenCalledWith(THREE[0]);
    expect(controller.getState()).toMatchObject({ text: "València", open: false, chosen: true });
  });

  it("si el mapa no está cargado cuando llega la respuesta, no centra y avisa", async () => {
    const { clock, network, onCenter, controller } = setup({ mapReady: false });
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "enter" });
    network.calls[0]?.resolve(list());
    await settle();
    expect(onCenter).not.toHaveBeenCalled();
    expect(controller.getState()).toMatchObject({ phase: "mapUnavailable", open: true });
  });

  it("el mapa se comprueba al llegar la respuesta y no al pulsar Intro", async () => {
    const { clock, network, onCenter, controller, ready } = setup({ mapReady: false });
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "enter" });
    ready.value = true;
    network.calls[0]?.resolve(list());
    await settle();
    expect(onCenter).toHaveBeenCalledWith(THREE[0]);
  });

  it("si se edita antes de que llegue la respuesta, no elige", async () => {
    const { clock, network, onCenter, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    controller.dispatch({ type: "enter" });
    type(controller, "vale");
    network.calls[0]?.resolve(list());
    await settle();
    expect(onCenter).not.toHaveBeenCalled();
  });
});

describe("elegir y volver a elegir", () => {
  it("elegir con el mapa cargado centra una vez y deja el campo con el nombre", async () => {
    const { clock, network, onCenter, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    network.calls[0]?.resolve(list());
    await settle();
    controller.dispatch({ type: "choose", index: 1 });
    expect(onCenter).toHaveBeenCalledTimes(1);
    expect(onCenter).toHaveBeenCalledWith(THREE[1]);
    expect(controller.getState()).toMatchObject({ text: "Valencia de Alcántara", open: false, chosen: true });
  });

  it("con el mapa sin cargar avisa; cuando carga, la misma opción se puede volver a elegir", async () => {
    const { clock, network, onCenter, controller, ready } = setup({ mapReady: false });
    type(controller, "val");
    clock.advance(300);
    network.calls[0]?.resolve(list());
    await settle();
    controller.dispatch({ type: "choose", index: 0 });
    expect(controller.getState().phase).toBe("mapUnavailable");
    expect(onCenter).not.toHaveBeenCalled();
    ready.value = true;
    controller.dispatch({ type: "choose", index: 0 });
    expect(onCenter).toHaveBeenCalledWith(THREE[0]);
  });
});

describe("fallos", () => {
  it("un límite superado muestra los segundos y no vuelve a pedir por su cuenta", async () => {
    const { clock, network, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    network.calls[0]?.reject(new ThrottledError(7));
    await settle();
    expect(controller.getState()).toMatchObject({ phase: "throttled", retryAfterSeconds: 7, open: true });
    clock.advance(10 * 60 * 1000);
    await settle();
    expect(network.calls).toHaveLength(1);
  });

  it("un error de la API pasa a error genérico y «Reintentar» pide al momento", async () => {
    const { clock, network, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    network.calls[0]?.reject(new HttpStatusError(500));
    await settle();
    expect(controller.getState().phase).toBe("failed");
    controller.dispatch({ type: "retry" });
    expect(network.calls).toHaveLength(2);
    expect(network.calls[1]?.query).toBe("val");
    expect(controller.getState().phase).toBe("pending");
    network.calls[1]?.resolve(list());
    await settle();
    expect(controller.getState().phase).toBe("results");
  });

  it("un error que no se conoce se registra y sale como error genérico", async () => {
    const { clock, network, logError, controller } = setup();
    type(controller, "val");
    clock.advance(300);
    const bug = new RangeError("fallo del código");
    network.calls[0]?.reject(bug);
    await settle();
    expect(logError).toHaveBeenCalledWith(bug);
    expect(controller.getState().phase).toBe("failed");
  });

  it("un aborto no es un fallo: no se registra ni cambia el estado", async () => {
    const { clock, network, logError, controller } = setup();
    type(controller, "va");
    clock.advance(300);
    type(controller, "val");
    clock.advance(300);
    expect(network.calls[0]?.signal.aborted).toBe(true);
    await settle();
    expect(logError).not.toHaveBeenCalled();
    expect(controller.getState().phase).toBe("pending");
  });
});

describe("suscripción y cancelación", () => {
  it("avisa a los suscritos cuando cambia el estado y deja de avisar al darse de baja", () => {
    const { controller } = setup();
    const listener = vi.fn();
    const unsubscribe = controller.subscribe(listener);
    type(controller, "va");
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
    type(controller, "val");
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it("un evento que no cambia nada no avisa y mantiene la misma instantánea", () => {
    const { controller } = setup();
    const before = controller.getState();
    const listener = vi.fn();
    controller.subscribe(listener);
    controller.dispatch({ type: "arrowDown" });
    expect(listener).not.toHaveBeenCalled();
    expect(controller.getState()).toBe(before);
  });

  it("cancel aborta la petición en vuelo y la espera pendiente", () => {
    const { clock, network, controller } = setup();
    type(controller, "va");
    clock.advance(300);
    type(controller, "val");
    controller.cancel();
    expect(network.calls[0]?.signal.aborted).toBe(true);
    expect(clock.pending).toBe(0);
    clock.advance(1000);
    expect(network.calls).toHaveLength(1);
  });
});
