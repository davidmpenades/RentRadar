import { describe, expect, it } from "vitest";

import { createFakeClock } from "../testing/fakeClock";
import { createWriteClient, type ResponseReader, type WriteFetchInit } from "./writeClient";

const TIMEOUT_MS = 10_000;
const TOKEN_A = "a".repeat(32);
const TOKEN_B = "b".repeat(32);
const URL = "/api/v1/things/";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

const csrfFailed = () => jsonResponse({ code: "csrf_failed" }, 403);

type Call = { url: string; init: WriteFetchInit };
type Responder = Response | Error | ((init: WriteFetchInit, call: number) => Promise<Response>);

function setup(responders: Responder[], cookies: () => string = () => `csrftoken=${TOKEN_A}`, onRefresh: () => void = () => undefined) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  let refreshed = 0;
  const client = createWriteClient({
    fetch: (url, init) => {
      calls.push({ url, init });
      const responder = responders[Math.min(calls.length - 1, responders.length - 1)];
      if (responder === undefined) return Promise.reject(new Error("Sin respuestas preparadas"));
      if (responder instanceof Error) return Promise.reject(responder);
      if (typeof responder === "function") return responder(init, calls.length);
      return Promise.resolve(responder.clone());
    },
    readCookies: cookies,
    refreshSession: () => {
      refreshed += 1;
      onRefresh();
      return Promise.resolve();
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });
  return {
    clock,
    calls,
    client,
    get refreshed() {
      return refreshed;
    },
  };
}

function neverResponds(init: WriteFetchInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
  });
}

function bodyThatIsCutOff(): Promise<Response> {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.error(new TypeError("network error"));
    },
  });
  return Promise.resolve(new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }));
}

const status = async (reader: ResponseReader) => reader.status;
const request = { method: "POST", url: URL, timeoutMs: TIMEOUT_MS } as const;
const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe("el envío", () => {
  it("manda un JSON con el token leído de la cookie y las cookies del mismo origen", async () => {
    const { client, calls } = setup([jsonResponse({ ok: true })]);

    expect(await client.execute({ ...request, json: { a: 1 } }, status)).toBe(200);

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(URL);
    expect(calls[0]?.init).toMatchObject({
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": TOKEN_A },
      body: '{"a":1}',
    });
  });

  it("con un formulario manda el mismo FormData y deja que el navegador ponga el Content-Type", async () => {
    const { client, calls } = setup([jsonResponse({}, 201)]);
    const form = new FormData();
    form.append("file", new Blob(["x"]), "photo.jpg");

    await client.execute({ ...request, form }, status);

    expect(calls[0]?.init.body).toBe(form);
    expect(calls[0]?.init.headers).toEqual({ "X-CSRFToken": TOKEN_A });
  });

  it("un DELETE no lleva cuerpo ni Content-Type", async () => {
    const { client, calls } = setup([new Response(null, { status: 204 })]);

    await client.execute({ method: "DELETE", url: URL, timeoutMs: TIMEOUT_MS }, status);

    expect(calls[0]?.init).toMatchObject({ method: "DELETE", headers: { "X-CSRFToken": TOKEN_A } });
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it.each([
    ["sin cookie", ""],
    ["con un token demasiado corto", "csrftoken=abc"],
    ["con un token con caracteres ajenos", `csrftoken=${"a".repeat(31)}!`],
  ])("%s no manda cabecera de token", async (_name, cookies) => {
    const { client, calls } = setup([jsonResponse({})], () => cookies);

    await client.execute({ ...request, json: {} }, status);

    expect(calls[0]?.init.headers).toEqual({ "Content-Type": "application/json" });
  });

  it("lee la cookie en cada envío, no una vez", async () => {
    let token = TOKEN_A;
    const { client, calls } = setup([jsonResponse({}), jsonResponse({})], () => `csrftoken=${token}`);

    await client.execute({ ...request, json: {} }, status);
    token = TOKEN_B;
    await client.execute({ ...request, json: {} }, status);

    expect(calls.map((call) => call.init.headers?.["X-CSRFToken"])).toEqual([TOKEN_A, TOKEN_B]);
  });
});

describe("CSRF vencido", () => {
  it("renueva la sesión y reintenta una vez con el token nuevo", async () => {
    let token = TOKEN_A;
    const harness = setup(
      [csrfFailed(), jsonResponse({ ok: true }, 201)],
      () => `csrftoken=${token}`,
      () => {
        token = TOKEN_B;
      },
    );

    expect(await harness.client.execute({ ...request, json: {} }, status)).toBe(201);

    expect(harness.refreshed).toBe(1);
    expect(harness.calls.map((call) => call.init.headers?.["X-CSRFToken"])).toEqual([TOKEN_A, TOKEN_B]);
  });

  it("si el segundo intento también falla por CSRF, se rinde sin más vueltas", async () => {
    const harness = setup([csrfFailed()]);

    expect(await harness.client.execute({ ...request, json: {} }, status)).toEqual({ kind: "failed", reason: "csrf" });

    expect(harness.calls).toHaveLength(2);
    expect(harness.refreshed).toBe(1);
  });

  it("reenvía el mismo FormData en el reintento", async () => {
    const harness = setup([csrfFailed(), jsonResponse({}, 201)]);
    const form = new FormData();

    await harness.client.execute({ ...request, form }, status);

    expect(harness.calls.map((call) => call.init.body)).toEqual([form, form]);
  });

  it("un 403 que no es de CSRF no se reintenta y llega a quien interpreta con su cuerpo", async () => {
    const harness = setup([jsonResponse({ code: "forbidden" }, 403)]);

    const outcome = await harness.client.execute(request, async (reader) => ({
      status: reader.status,
      error: await reader.apiError(),
    }));

    expect(outcome).toEqual({ status: 403, error: { code: "forbidden" } });
    expect(harness.calls).toHaveLength(1);
    expect(harness.refreshed).toBe(0);
  });

  it("un 403 sin cuerpo JSON tampoco es de CSRF", async () => {
    const harness = setup([new Response("<html>", { status: 403, headers: { "Content-Type": "text/html" } })]);

    expect(await harness.client.execute(request, status)).toBe(403);

    expect(harness.calls).toHaveLength(1);
  });

  it("un código csrf_failed con otro estado no se reintenta", async () => {
    const harness = setup([jsonResponse({ code: "csrf_failed" }, 400)]);

    expect(await harness.client.execute(request, status)).toBe(400);

    expect(harness.refreshed).toBe(0);
  });
});

describe("plazo, red y cancelación", () => {
  it("un plazo vencido sin respuesta es un fallo de plazo y limpia el temporizador", async () => {
    const harness = setup([neverResponds]);

    const pending = harness.client.execute(request, status);
    await tick();
    harness.clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(harness.clock.pending).toBe(0);
  });

  it("el plazo de cada envío es el que pide quien llama", async () => {
    const harness = setup([neverResponds]);

    const pending = harness.client.execute({ ...request, timeoutMs: 30_000 }, status);
    await tick();
    harness.clock.advance(TIMEOUT_MS);
    await tick();
    expect(harness.clock.pending).toBe(1);
    harness.clock.advance(20_000);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
  });

  it("el plazo cubre también el cuerpo que no llega", async () => {
    const harness = setup([
      (init) =>
        Promise.resolve(
          new Response(
            new ReadableStream<Uint8Array>({
              start(controller) {
                // Cabeceras recibidas y cuerpo que nunca llega: al abortar, fetch corta el flujo
                init.signal.addEventListener("abort", () => controller.error(init.signal.reason), { once: true });
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        ),
    ]);

    const pending = harness.client.execute(request, async (reader) => reader.json());
    await tick();
    harness.clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
  });

  it("un TypeError de fetch es un fallo de red", async () => {
    const { client } = setup([new TypeError("Failed to fetch")]);

    expect(await client.execute(request, status)).toEqual({ kind: "failed", reason: "network" });
  });

  it("un cuerpo cortado a mitad es un fallo de red", async () => {
    const { client } = setup([bodyThatIsCutOff]);

    expect(await client.execute(request, async (reader) => reader.json())).toEqual({ kind: "failed", reason: "network" });
  });

  it("un error que no es de red ni de plazo es del código y se propaga", async () => {
    const { client } = setup([new RangeError("fallo del código")]);

    await expect(client.execute(request, status)).rejects.toThrow("fallo del código");
  });

  it("un error al interpretar la respuesta se propaga", async () => {
    const { client } = setup([jsonResponse({})]);

    await expect(
      client.execute(request, () => {
        throw new RangeError("interpretación rota");
      }),
    ).rejects.toThrow("interpretación rota");
  });

  it("cancelar desde fuera rechaza con el motivo, no es un fallo", async () => {
    const harness = setup([neverResponds]);
    const controller = new AbortController();
    const reason = new DOMException("cancelado", "AbortError");

    const pending = harness.client.execute(request, status, controller.signal);
    await tick();
    controller.abort(reason);

    await expect(pending).rejects.toBe(reason);
    expect(harness.clock.pending).toBe(0);
  });

  it("una señal ya cancelada no envía nada", async () => {
    const harness = setup([jsonResponse({})]);
    const controller = new AbortController();
    controller.abort(new DOMException("cancelado", "AbortError"));

    await expect(harness.client.execute(request, status, controller.signal)).rejects.toThrow();
    expect(harness.calls).toHaveLength(0);
  });

  it("cada intento tiene su propio plazo", async () => {
    const harness = setup([csrfFailed(), neverResponds]);

    const pending = harness.client.execute(request, status);
    await tick();
    await tick();
    harness.clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(harness.calls).toHaveLength(2);
  });
});

describe("lectura del cuerpo", () => {
  it("lee un JSON declarado como tal y lo da dos veces", async () => {
    const { client } = setup([jsonResponse({ a: 1 }, 201)]);

    const outcome = await client.execute(request, async (reader) => [await reader.json(), await reader.json()]);

    expect(outcome).toEqual([{ a: 1 }, { a: 1 }]);
  });

  it.each([
    ["con otro Content-Type", () => new Response('{"a":1}', { headers: { "Content-Type": "text/html" } })],
    ["sin Content-Type", () => new Response(null, { status: 204 })],
    ["con JSON roto", () => new Response('{"a', { headers: { "Content-Type": "application/json" } })],
  ])("un cuerpo %s se lee como undefined", async (_name, make) => {
    const { client } = setup([make()]);

    expect(await client.execute(request, async (reader) => reader.json())).toBeUndefined();
  });

  it("admite parámetros de texto suelto, como los de invalid_parameters", async () => {
    const body = { code: "invalid_parameters", params: { asset_id: "asset_id_invalid" } };
    const { client } = setup([jsonResponse(body, 400)]);

    expect(await client.execute(request, async (reader) => reader.apiError())).toEqual(body);
  });

  it("lee el error de la API con su código, sus parámetros y su espera", async () => {
    const body = { code: "invalid_fields", params: { file: ["file_corrupt"] }, retry_after: 7 };
    const { client } = setup([jsonResponse(body, 400)]);

    expect(await client.execute(request, async (reader) => reader.apiError())).toEqual(body);
  });

  it.each([
    ["con una clave de más", { code: "x", extra: 1 }],
    ["sin código", { params: {} }],
    ["con un código que no es texto", { code: 5 }],
    ["con parámetros que no son texto ni listas", { code: "x", params: { file: 5 } }],
    ["con una lista de parámetros con números", { code: "x", params: { file: [5] } }],
    ["con una espera de cero", { code: "x", retry_after: 0 }],
    ["con una espera decimal", { code: "x", retry_after: 1.5 }],
  ])("un error de la API %s no es un error válido", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 400)]);

    expect(await client.execute(request, async (reader) => reader.apiError())).toBeNull();
  });
});
