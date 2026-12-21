import { afterEach, describe, expect, it, vi } from "vitest";

import openapi from "../../../backend/openapi.json";
import {
  createOwnAssetsFetcher,
  fetchOwnAssets,
  ownAssetListSchema,
  ownAssetSchema,
  type OwnAssetsFetchInit,
} from "./ownAssets";
import { MAX_PHOTOS } from "./assetDetail";
import { MAX_ASSETS } from "./validate";

const TIMEOUT_MS = 10_000;

// Reloj a mano: los temporizadores pendientes se ven y solo vencen con advance
function createFakeClock() {
  let now = 0;
  let nextHandle = 1;
  const timers = new Map<number, { dueAt: number; callback: () => void }>();
  return {
    setTimer(callback: () => void, ms: number): number {
      const handle = nextHandle++;
      timers.set(handle, { dueAt: now + ms, callback });
      return handle;
    },
    clearTimer(handle: number): void {
      timers.delete(handle);
    },
    advance(ms: number): void {
      const target = now + ms;
      for (;;) {
        const due = [...timers.entries()]
          .filter(([, timer]) => timer.dueAt <= target)
          .sort(([, a], [, b]) => a.dueAt - b.dueAt)[0];
        if (!due) break;
        const [handle, timer] = due;
        timers.delete(handle);
        now = timer.dueAt;
        timer.callback();
      }
      now = target;
    },
    get pending(): number {
      return timers.size;
    },
  };
}

function ownAsset(overrides: Record<string, unknown> = {}) {
  return {
    public_id: crypto.randomUUID(),
    title: "Kayak doble",
    category_slug: "kayak",
    category_name: "Kayak",
    price: "12.50",
    currency: "EUR",
    price_unit: "day",
    status: "active",
    photos: [],
    location_is_municipality_center: false,
    ...overrides,
  };
}

function photo(overrides: Record<string, unknown> = {}) {
  return { public_id: crypto.randomUUID(), width: 1600, height: 1200, ...overrides };
}

function list(results: unknown[] = [ownAsset()], incomplete = false) {
  return { results, incomplete };
}

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

// Deja pasar las tareas pendientes de la plataforma (flujos del cuerpo de Response incluidos)
function tick(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

type Call = { url: string; init: OwnAssetsFetchInit };

function setup(respond: (init: OwnAssetsFetchInit, url: string) => Promise<Response>) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  const fetchList = createOwnAssetsFetcher({
    fetch: (url, init) => {
      calls.push({ url, init });
      return respond(init, url);
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
    timeoutMs: TIMEOUT_MS,
  });
  return { clock, calls, fetchList };
}

const answer = (response: Response) => () => Promise.resolve(response);

// Un fetch que respeta la señal: se rechaza con su motivo cuando se aborta
function neverResponds(init: OwnAssetsFetchInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
  });
}

// Llegan las cabeceras pero el cuerpo se corta a mitad: el flujo falla con un TypeError
function bodyThatIsCutOff(): Promise<Response> {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.error(new TypeError("network error"));
    },
  });
  return Promise.resolve(new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }));
}

async function rejection(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("La promesa se esperaba rechazada");
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("la petición", () => {
  it("pide la ruta del contrato con las cookies del mismo origen, sin cuerpo ni cabeceras", async () => {
    const { calls, fetchList } = setup(answer(jsonResponse(list())));

    await fetchList();

    expect(calls).toHaveLength(1);
    const call = calls[0];
    expect(call?.url).toBe("/api/v1/me/assets/");
    expect(call?.init.credentials).toBe("same-origin");
    expect(Object.keys(call?.init ?? {}).sort()).toEqual(["credentials", "signal"]);
    expect(Object.keys(openapi.paths)).toContain(call?.url);
    expect(openapi.paths["/api/v1/me/assets/"].get.operationId).toBe("listOwnAssets");
  });

  it("el tope que acepta es el de la lista pública", () => {
    expect(MAX_ASSETS).toBe(200);
  });
});

describe("una respuesta válida", () => {
  it("devuelve la lista tal cual", async () => {
    const body = list([ownAsset({ status: "paused" }), ownAsset()], true);
    const { fetchList } = setup(answer(jsonResponse(body)));

    expect(await fetchList()).toEqual({ kind: "loaded", list: body });
  });

  it("una lista vacía y completa es válida", async () => {
    const { fetchList } = setup(answer(jsonResponse(list([]))));

    expect(await fetchList()).toEqual({ kind: "loaded", list: { results: [], incomplete: false } });
  });

  it("200 bienes caben", async () => {
    const results = Array.from({ length: MAX_ASSETS }, () => ownAsset());
    const { fetchList } = setup(answer(jsonResponse(list(results))));

    expect((await fetchList()).kind).toBe("loaded");
  });
});

describe("las fotos y la marca del centro", () => {
  it("acepta entre 0 y 10 fotos en el orden recibido y la marca", async () => {
    const photos = Array.from({ length: MAX_PHOTOS }, () => photo());
    const body = list([ownAsset({ photos, location_is_municipality_center: true, status: "paused" }), ownAsset()]);
    const { fetchList } = setup(answer(jsonResponse(body)));

    const outcome = await fetchList();

    expect(outcome).toEqual({ kind: "loaded", list: body });
    if (outcome.kind === "loaded") expect(outcome.list.results[0]?.photos.map((p) => p.public_id)).toEqual(photos.map((p) => p.public_id));
  });

  it("el esquema no deja pasar ninguna coordenada", () => {
    expect(ownAssetSchema.safeParse(ownAsset({ latitude: 40.4 })).success).toBe(false);
    expect(ownAssetSchema.safeParse(ownAsset({ exact_location: { latitude: 40.4, longitude: -3.7 } })).success).toBe(false);
  });
});

describe("una respuesta inválida", () => {
  const invalid = [
    ["un bien con latitude de más", list([ownAsset({ latitude: 39.4 })])],
    ["un bien con privacy_radius de más", list([ownAsset({ privacy_radius: 1000 })])],
    ["un bien con un id interno de más", list([ownAsset({ id: 7 })])],
    ["un bien con description de más", list([ownAsset({ description: "Texto" })])],
    ["un bien sin status", list([ownAsset({ status: undefined })])],
    ["un bien sin título", list([ownAsset({ title: undefined })])],
    ["un status desconocido", list([ownAsset({ status: "archived" })])],
    ["un status que no es texto", list([ownAsset({ status: 1 })])],
    ["un bien sin photos", list([ownAsset({ photos: undefined })])],
    ["photos que no es una lista", list([ownAsset({ photos: {} })])],
    ["más de 10 fotos", list([ownAsset({ photos: Array.from({ length: MAX_PHOTOS + 1 }, () => photo()) })])],
    ["fotos con el mismo id", list([ownAsset({ photos: [photo({ public_id: "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11" }), photo({ public_id: "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11" })] })])],
    ["una foto con storage_key de más", list([ownAsset({ photos: [photo({ storage_key: "a".repeat(32) })] })])],
    ["una foto sin width", list([ownAsset({ photos: [photo({ width: undefined })] })])],
    ["una foto con un id que no es un UUID", list([ownAsset({ photos: [photo({ public_id: "uno" })] })])],
    ["un bien sin la marca del centro", list([ownAsset({ location_is_municipality_center: undefined })])],
    ["una marca del centro que no es booleana", list([ownAsset({ location_is_municipality_center: "yes" })])],
    ["un precio con un solo decimal", list([ownAsset({ price: "12.3" })])],
    ["un precio NaN", list([ownAsset({ price: "NaN" })])],
    ["un precio numérico", list([ownAsset({ price: 12.5 })])],
    ["una unidad desconocida", list([ownAsset({ price_unit: "year" })])],
    ["una moneda desconocida", list([ownAsset({ currency: "USD" })])],
    ["un título en blanco", list([ownAsset({ title: "   " })])],
    ["una categoría vacía", list([ownAsset({ category_slug: "" })])],
    ["un identificador que no es un UUID", list([ownAsset({ public_id: "uno" })])],
    ["identificadores repetidos", list([ownAsset({ public_id: "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11" }), ownAsset({ public_id: "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11" })])],
    ["más de 200 bienes", list(Array.from({ length: MAX_ASSETS + 1 }, () => ownAsset()))],
    ["una raíz sin incomplete", { results: [] }],
    ["una raíz sin results", { incomplete: false }],
    ["una raíz con un campo de más", { ...list(), total: 1 }],
    ["incomplete que no es booleano", list([], "no" as unknown as boolean)],
    ["una lista que no es una lista", { results: {}, incomplete: false }],
    ["null", null],
  ] as const;

  it.each(invalid)("%s es inválida", async (_name, body) => {
    const { fetchList } = setup(answer(jsonResponse(body)));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un contenido que no es JSON con 200 es inválido", async () => {
    const html = new Response("<!doctype html>", { status: 200, headers: { "Content-Type": "text/html" } });
    const { fetchList } = setup(answer(html));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un JSON roto con 200 es inválido", async () => {
    const broken = new Response("{no", { status: 200, headers: { "Content-Type": "application/json" } });
    const { fetchList } = setup(answer(broken));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "invalid" });
  });
});

describe("los estados de la respuesta", () => {
  it("un 401 es sesión caducada y no lee el cuerpo", async () => {
    const response = jsonResponse({ code: "not_authenticated" }, { status: 401 });
    const json = vi.spyOn(response, "json");
    const text = vi.spyOn(response, "text");
    const { fetchList } = setup(answer(response));

    expect(await fetchList()).toEqual({ kind: "expired" });
    expect(json).not.toHaveBeenCalled();
    expect(text).not.toHaveBeenCalled();
  });

  it("un 429 es límite de peticiones", async () => {
    const { fetchList } = setup(answer(jsonResponse({ code: "throttled", retry_after: 3 }, { status: 429 })));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "throttled" });
  });

  it.each([403, 404, 405, 500, 503])("un %d es un error del servidor", async (status) => {
    const { fetchList } = setup(answer(jsonResponse({ code: "x" }, { status })));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "server" });
  });

  it("los errores no leen el cuerpo", async () => {
    const response = jsonResponse({ code: "internal_error" }, { status: 500 });
    const json = vi.spyOn(response, "json");
    const { fetchList } = setup(answer(response));

    await fetchList();

    expect(json).not.toHaveBeenCalled();
  });
});

describe("red y tiempo", () => {
  it("un fetch que falla con un TypeError es un fallo de red", async () => {
    const { fetchList, clock } = setup(() => Promise.reject(new TypeError("Failed to fetch")));

    expect(await fetchList()).toEqual({ kind: "failed", reason: "network" });
    expect(clock.pending).toBe(0);
  });

  it("un cuerpo cortado a mitad es un fallo de red", async () => {
    const { fetchList } = setup(bodyThatIsCutOff);

    expect(await fetchList()).toEqual({ kind: "failed", reason: "network" });
  });

  it("a los 10 s sin respuesta aborta la petición y es un fallo de tiempo", async () => {
    const { fetchList, clock, calls } = setup(neverResponds);

    const pending = fetchList();
    await tick();
    clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(calls[0]?.init.signal.aborted).toBe(true);
    expect(clock.pending).toBe(0);
  });

  it("antes de los 10 s la petición sigue en curso", async () => {
    const { fetchList, clock, calls } = setup(neverResponds);

    void fetchList();
    await tick();
    clock.advance(TIMEOUT_MS - 1);

    expect(calls[0]?.init.signal.aborted).toBe(false);
  });

  it("el AbortError de quien llama sale tal cual", async () => {
    const { fetchList } = setup(neverResponds);
    const controller = new AbortController();

    const pending = rejection(fetchList(controller.signal));
    await tick();
    controller.abort();

    const error = await pending;
    expect(error).toBeInstanceOf(DOMException);
    expect((error as DOMException).name).toBe("AbortError");
  });

  it("una señal ya cancelada no llega a pedir nada", async () => {
    const { fetchList, calls } = setup(answer(jsonResponse(list())));
    const controller = new AbortController();
    controller.abort();

    await rejection(fetchList(controller.signal));

    expect(calls).toHaveLength(0);
  });

  it("un error que no es de red ni de tiempo se propaga", async () => {
    const failure = new RangeError("fallo del código");
    const { fetchList } = setup(() => Promise.reject(failure));

    expect(await rejection(fetchList())).toBe(failure);
  });
});

describe("la instancia real", () => {
  it("usa fetch con las cookies del mismo origen", async () => {
    const realFetch = vi.fn(() => Promise.resolve(jsonResponse(list([]))));
    vi.stubGlobal("fetch", realFetch);

    expect(await fetchOwnAssets()).toEqual({ kind: "loaded", list: { results: [], incomplete: false } });

    expect(realFetch).toHaveBeenCalledTimes(1);
    const [url, init] = realFetch.mock.calls[0] as unknown as [string, OwnAssetsFetchInit];
    expect(url).toBe("/api/v1/me/assets/");
    expect(init.credentials).toBe("same-origin");
  });
});

describe("esquema Zod frente a openapi.json", () => {
  const schemas = openapi.components.schemas;

  function keysOf(shape: object): string[] {
    return Object.keys(shape).sort();
  }

  it("la raíz tiene las mismas claves que OwnAssetList", () => {
    const component = schemas.OwnAssetList;
    expect(keysOf(ownAssetListSchema.shape)).toEqual(keysOf(component.properties));
    expect(keysOf(ownAssetListSchema.shape)).toEqual([...component.required].sort());
  });

  it("cada bien tiene las mismas claves que OwnAsset", () => {
    const component = schemas.OwnAsset;
    expect(keysOf(ownAssetSchema.shape)).toEqual(keysOf(component.properties));
    expect(keysOf(ownAssetSchema.shape)).toEqual([...component.required].sort());
  });

  it("el máximo de fotos es el del contrato", () => {
    expect(schemas.OwnAsset.properties.photos.maxItems).toBe(MAX_PHOTOS);
  });
});
