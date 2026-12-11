import { afterEach, describe, expect, it, vi } from "vitest";

import openapi from "../../../backend/openapi.json";
import {
  assetDetailSchema,
  createAssetDetailFetcher,
  fetchAssetDetail,
  MAX_PHOTOS,
} from "./assetDetail";
import type { FetchInit } from "./publicAssets";

const ASSET_ID = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";
const TIMEOUT_MS = 10_000;

// Reloj a mano: los temporizadores pendientes solo vencen con advance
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

function photo(overrides: Record<string, unknown> = {}) {
  return { public_id: crypto.randomUUID(), width: 1600, height: 1200, ...overrides };
}

function detail(overrides: Record<string, unknown> = {}) {
  return {
    title: "Piscina con zona de césped",
    category_slug: "pool",
    category_name: "Piscina",
    description: "Piscina de ocho por cuatro metros.\nCon zona de césped.",
    price: "25.50",
    currency: "EUR",
    price_unit: "hour",
    privacy_radius: 2000,
    photos: [photo(), photo()],
    ...overrides,
  };
}

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

type Call = { url: string; init: FetchInit };

function setup(respond: (init: FetchInit, url: string) => Promise<Response>) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  const fetchDetail = createAssetDetailFetcher({
    fetch: (url, init) => {
      calls.push({ url, init });
      return respond(init, url);
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
    timeoutMs: TIMEOUT_MS,
  });
  return { clock, calls, fetchDetail };
}

function neverResponds(init: FetchInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
  });
}

// Llegan las cabeceras pero el cuerpo no termina; el flujo falla al abortar la señal
function bodyThatNeverArrives(init: FetchInit): Promise<Response> {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      init.signal.addEventListener("abort", () => controller.error(init.signal.reason), {
        once: true,
      });
    },
  });
  return Promise.resolve(
    new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }),
  );
}

// Deja pasar las tareas pendientes de la plataforma (flujos del cuerpo de Response incluidos)
function tick(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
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
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("fetchAssetDetail: la petición", () => {
  it("pide la ruta del bien, sin credenciales, cabeceras ni cuerpo", async () => {
    const { calls, fetchDetail } = setup(() => Promise.resolve(jsonResponse(detail())));
    await fetchDetail(ASSET_ID, new AbortController().signal);
    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(`/api/v1/public/assets/${ASSET_ID}/`);
    expect(calls[0]?.init.credentials).toBe("omit");
    expect(Object.keys(calls[0]?.init ?? {}).sort()).toEqual(["credentials", "signal"]);
  });

  it("codifica el identificador para que no cambie la ruta", async () => {
    const { calls, fetchDetail } = setup(() => Promise.resolve(jsonResponse(detail())));
    await fetchDetail("../me/assets?x=1", new AbortController().signal);
    expect(calls[0]?.url).toBe("/api/v1/public/assets/..%2Fme%2Fassets%3Fx%3D1/");
  });

  it("la ruta es la de la descripción OpenAPI y solo tiene GET", async () => {
    const { calls, fetchDetail } = setup(() => Promise.resolve(jsonResponse(detail())));
    await fetchDetail(ASSET_ID, new AbortController().signal);
    const declared = "/api/v1/public/assets/{asset_id}/";
    const paths: Record<string, Record<string, { operationId?: string }>> = openapi.paths;

    expect(calls[0]?.url.replace(ASSET_ID, "{asset_id}")).toBe(declared);
    expect(Object.keys(paths[declared] ?? {})).toEqual(["get"]);
    expect(paths[declared]?.get?.operationId).toBe("getPublicAssetDetail");
  });

  it("la instancia real usa fetch sin credenciales y un tiempo máximo de 10 s", async () => {
    const realFetch = vi.fn(() => Promise.resolve(jsonResponse(detail())));
    vi.stubGlobal("fetch", realFetch);
    const setTimeoutSpy = vi.spyOn(globalThis, "setTimeout");

    await fetchAssetDetail(ASSET_ID, new AbortController().signal);

    const [url, init] = realFetch.mock.calls[0] as unknown as [string, FetchInit];
    expect(url).toBe(`/api/v1/public/assets/${ASSET_ID}/`);
    expect(init.credentials).toBe("omit");
    expect(setTimeoutSpy.mock.calls.some(([, ms]) => ms === TIMEOUT_MS)).toBe(true);
  });
});

describe("fetchAssetDetail: el resultado", () => {
  it("devuelve la ficha validada", async () => {
    const body = detail();
    const { fetchDetail } = setup(() => Promise.resolve(jsonResponse(body)));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({
      status: "loaded",
      detail: body,
    });
  });

  it("acepta una ficha sin fotos y otra con diez", async () => {
    for (const photos of [[], Array.from({ length: MAX_PHOTOS }, () => photo())]) {
      const { fetchDetail } = setup(() => Promise.resolve(jsonResponse(detail({ photos }))));
      const outcome = await fetchDetail(ASSET_ID, new AbortController().signal);
      expect(outcome.status).toBe("loaded");
    }
  });

  it("un 404 es «no disponible» y no lee el cuerpo", async () => {
    const response = jsonResponse({ code: "not_found" }, { status: 404 });
    const { fetchDetail } = setup(() => Promise.resolve(response));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({ status: "notFound" });
    expect(response.bodyUsed).toBe(false);
  });

  it.each([
    [429, "throttled"],
    [500, "server"],
    [503, "server"],
    [400, "server"],
    [403, "server"],
    [301, "server"],
  ])("un %i es un fallo «%s» y no lee el cuerpo", async (status, reason) => {
    const response = jsonResponse({ code: "x" }, { status });
    const { fetchDetail } = setup(() => Promise.resolve(response));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({
      status: "failed",
      reason,
    });
    expect(response.bodyUsed).toBe(false);
  });

  it("un 200 sin JSON (la página de la aplicación) es una respuesta inválida", async () => {
    const html = new Response("<html></html>", { headers: { "Content-Type": "text/html" } });
    const { fetchDetail } = setup(() => Promise.resolve(html));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({
      status: "failed",
      reason: "invalid",
    });
  });

  it("un JSON roto es una respuesta inválida", async () => {
    const broken = new Response('{"title":', { headers: { "Content-Type": "application/json" } });
    const { fetchDetail } = setup(() => Promise.resolve(broken));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({
      status: "failed",
      reason: "invalid",
    });
  });

  it("un fallo de red (TypeError de fetch) es «network»", async () => {
    const { fetchDetail } = setup(() => Promise.reject(new TypeError("Failed to fetch")));
    expect(await fetchDetail(ASSET_ID, new AbortController().signal)).toEqual({
      status: "failed",
      reason: "network",
    });
  });

  it("pasados 10 s sin respuesta aborta la petición y es «timeout»", async () => {
    let captured: AbortSignal | undefined;
    const { clock, fetchDetail } = setup((init) => {
      captured = init.signal;
      return neverResponds(init);
    });
    const pending = fetchDetail(ASSET_ID, new AbortController().signal);
    clock.advance(TIMEOUT_MS - 1);
    expect(captured?.aborted).toBe(false);
    clock.advance(1);

    expect(await pending).toEqual({ status: "failed", reason: "timeout" });
    expect(captured?.aborted).toBe(true);
    expect(clock.pending).toBe(0);
  });

  it("un cuerpo que no termina de llegar también vence a los 10 s", async () => {
    const { clock, fetchDetail } = setup(bodyThatNeverArrives);
    const pending = fetchDetail(ASSET_ID, new AbortController().signal);
    await tick();
    clock.advance(TIMEOUT_MS);
    expect(await pending).toEqual({ status: "failed", reason: "timeout" });
  });

  it("si aborta quien pidió, el AbortError sale tal cual", async () => {
    const controller = new AbortController();
    const { fetchDetail } = setup(neverResponds);
    const pending = fetchDetail(ASSET_ID, controller.signal);
    controller.abort(new DOMException("cancelada", "AbortError"));

    const error = await rejection(pending);
    expect(error).toBeInstanceOf(DOMException);
    expect((error as DOMException).name).toBe("AbortError");
  });

  it("un error inesperado se propaga y no se confunde con un fallo conocido", async () => {
    const failure = new RangeError("fallo del código");
    const { fetchDetail } = setup(() => Promise.reject(failure));
    expect(await rejection(fetchDetail(ASSET_ID, new AbortController().signal))).toBe(failure);
  });

  it("el fallo no lleva el cuerpo ni la dirección pedida", async () => {
    const { fetchDetail } = setup(() =>
      Promise.resolve(jsonResponse({ secret: "interno" }, { status: 500 })),
    );
    const outcome = await fetchDetail(ASSET_ID, new AbortController().signal);
    expect(JSON.stringify(outcome)).not.toContain("interno");
    expect(JSON.stringify(outcome)).not.toContain(ASSET_ID);
  });
});

describe("assetDetailSchema: forma estricta", () => {
  async function outcomeOf(body: unknown) {
    const { fetchDetail } = setup(() => Promise.resolve(jsonResponse(body)));
    return fetchDetail(ASSET_ID, new AbortController().signal);
  }

  const invalid = { status: "failed", reason: "invalid" };

  it("una ficha con latitude de más es inválida", async () => {
    expect(await outcomeOf(detail({ latitude: 39.4 }))).toEqual(invalid);
  });

  it("una foto con un campo de más es inválida", async () => {
    expect(await outcomeOf(detail({ photos: [photo({ storage_key: "x" })] }))).toEqual(invalid);
  });

  it.each([
    "title",
    "category_slug",
    "category_name",
    "description",
    "price",
    "currency",
    "price_unit",
    "privacy_radius",
    "photos",
  ])("una ficha sin %s es inválida", async (key) => {
    const body: Record<string, unknown> = detail();
    delete body[key];
    expect(await outcomeOf(body)).toEqual(invalid);
  });

  it.each(["public_id", "width", "height"])("una foto sin %s es inválida", async (key) => {
    const broken: Record<string, unknown> = photo();
    delete broken[key];
    expect(await outcomeOf(detail({ photos: [broken] }))).toEqual(invalid);
  });

  it("más de diez fotos es inválido", async () => {
    const photos = Array.from({ length: MAX_PHOTOS + 1 }, () => photo());
    expect(await outcomeOf(detail({ photos }))).toEqual(invalid);
  });

  it("dos fotos con el mismo id es inválido", async () => {
    const repeated = photo();
    expect(await outcomeOf(detail({ photos: [repeated, { ...repeated }] }))).toEqual(invalid);
  });

  it.each(["no-es-un-uuid", "", "6F0C1D52-8C1A-4B7E-9F55-2F6C2F0B7A10X", 12])(
    "el id de foto %j es inválido",
    async (id) => {
      expect(await outcomeOf(detail({ photos: [photo({ public_id: id })] }))).toEqual(invalid);
    },
  );

  it.each([0, -1, 1.5, 10001, "1600", null])("un ancho de foto %j es inválido", async (width) => {
    expect(await outcomeOf(detail({ photos: [photo({ width })] }))).toEqual(invalid);
  });

  it.each(["", "   \n ", 5, null])("la descripción %j es inválida", async (description) => {
    expect(await outcomeOf(detail({ description }))).toEqual(invalid);
  });

  it("una descripción de más de 4000 caracteres es inválida y una de 4000 vale", async () => {
    expect(await outcomeOf(detail({ description: "a".repeat(4001) }))).toEqual(invalid);
    expect((await outcomeOf(detail({ description: "a".repeat(4000) }))).status).toBe("loaded");
  });

  it("conserva los saltos de línea de la descripción como texto", async () => {
    const outcome = await outcomeOf(detail({ description: "uno\n<b>dos</b>\n\ntres" }));
    expect(outcome).toMatchObject({ detail: { description: "uno\n<b>dos</b>\n\ntres" } });
  });

  it.each([
    { price: "25.5" },
    { price: "-1.00" },
    { currency: "USD" },
    { price_unit: "year" },
    { privacy_radius: 750 },
    { title: "   " },
  ])("un valor fuera de rango %j es inválido", async (change) => {
    expect(await outcomeOf(detail(change))).toEqual(invalid);
  });

  it.each([null, [], "ficha", 7])("el cuerpo %j no es una ficha", async (body) => {
    expect(await outcomeOf(body)).toEqual(invalid);
  });
});

describe("esquema Zod frente a openapi.json", () => {
  const schemas = openapi.components.schemas;

  it("la ficha tiene las claves del contrato, todas obligatorias", () => {
    const declared = schemas.PublicAssetDetail;
    expect(Object.keys(assetDetailSchema.shape).sort()).toEqual(Object.keys(declared.properties).sort());
    expect([...declared.required].sort()).toEqual(Object.keys(declared.properties).sort());
  });

  it("la foto tiene las claves del contrato, todas obligatorias", () => {
    const declared = schemas.PublicAssetPhoto;
    const photosSchema = assetDetailSchema.shape.photos;
    expect(Object.keys(photosSchema.element.shape).sort()).toEqual(Object.keys(declared.properties).sort());
    expect([...declared.required].sort()).toEqual(Object.keys(declared.properties).sort());
  });

  it("el máximo de fotos es el maxItems del contrato", () => {
    expect(schemas.PublicAssetDetail.properties.photos.maxItems).toBe(MAX_PHOTOS);
  });
});
