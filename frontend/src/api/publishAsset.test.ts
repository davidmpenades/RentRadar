import { describe, expect, it } from "vitest";

import { createFakeClock } from "../testing/fakeClock";
import { createPublishClient, PUBLISH_TIMEOUT_MS } from "./publishAsset";
import type { WriteFetchInit } from "./writeClient";

const ASSET = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const TOKEN = "a".repeat(32);

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

const noContent = () => new Response(null, { status: 204 });
const html = (status: number) => new Response("<html>", { status, headers: { "Content-Type": "text/html" } });

type Call = { url: string; init: WriteFetchInit };
type Responder = Response | Error | ((init: WriteFetchInit) => Promise<Response>);

function setup(responders: Responder[]) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  let refreshed = 0;
  const client = createPublishClient({
    fetch: (url, init) => {
      calls.push({ url, init });
      const responder = responders[Math.min(calls.length - 1, responders.length - 1)];
      if (responder === undefined) return Promise.reject(new Error("Sin respuestas preparadas"));
      if (responder instanceof Error) return Promise.reject(responder);
      if (typeof responder === "function") return responder(init);
      return Promise.resolve(responder.clone());
    },
    readCookies: () => `csrftoken=${TOKEN}`,
    refreshSession: () => {
      refreshed += 1;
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

const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe("publicar un bien", () => {
  it("hace un POST sin cuerpo a la ruta del bien, con el token y las cookies del mismo origen", async () => {
    const { client, calls } = setup([noContent()]);

    expect(await client.publish(ASSET)).toEqual({ kind: "published" });

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(`/api/v1/assets/${ASSET}/publish/`);
    expect(calls[0]?.init).toMatchObject({ method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": TOKEN } });
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it.each(["../x", "", ASSET.toUpperCase(), `${ASSET}/x`])(
    "el id %j con otra forma es un error del código: no se envía",
    async (assetId) => {
      const { client, calls } = setup([noContent()]);

      await expect(client.publish(assetId)).rejects.toThrow();
      expect(calls).toHaveLength(0);
    },
  );

  it("un 409 photos_required es que falta una foto", async () => {
    const { client } = setup([jsonResponse({ code: "photos_required" }, 409)]);

    expect(await client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "photos_required" } });
  });

  it("un 409 con otro código o sin JSON es una causa sin reconocer", async () => {
    expect(await setup([jsonResponse({ code: "otra_cosa" }, 409)]).client.publish(ASSET)).toEqual({
      kind: "failed",
      failure: { code: "unrecognized" },
    });
    expect(await setup([html(409)]).client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "unrecognized" } });
  });

  it.each([
    [401, { code: "not_authenticated" }, "not_authenticated"],
    [403, { code: "forbidden" }, "forbidden"],
    [404, { code: "not_found" }, "not_found"],
    [503, { code: "service_busy" }, "service_busy"],
    [500, { code: "internal_error" }, "internal_error"],
    [502, { code: "x" }, "internal_error"],
  ])("un %i da el código %s", async (statusCode, body, code) => {
    const { client } = setup([jsonResponse(body, statusCode)]);

    expect(await client.publish(ASSET)).toEqual({ kind: "failed", failure: { code } });
  });

  it("un 503 del proxy sin JSON también es el servicio ocupado", async () => {
    expect(await setup([html(503)]).client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "service_busy" } });
  });

  it("un 429 de la API lleva su espera en el cuerpo", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 42 }, 429)]);

    expect(await client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "throttled", retryAfterSeconds: 42 } });
  });

  it("un 429 del proxy sin JSON espera 10 s", async () => {
    const { client } = setup([html(429)]);

    expect(await client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "throttled", retryAfterSeconds: 10 } });
  });

  it("un 200 u otro estado inesperado es una respuesta inválida", async () => {
    const { client } = setup([jsonResponse({}, 200)]);

    expect(await client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });

  it("sin red o con el plazo vencido es un fallo que se puede reintentar: publicar es idempotente", async () => {
    expect(await setup([new TypeError("Failed to fetch")]).client.publish(ASSET)).toEqual({
      kind: "failed",
      failure: { code: "network" },
    });

    const harness = setup([neverResponds]);
    const pending = harness.client.publish(ASSET);
    await tick();
    harness.clock.advance(PUBLISH_TIMEOUT_MS);
    expect(await pending).toEqual({ kind: "failed", failure: { code: "timeout" } });
  });

  it("renueva la sesión y reintenta una vez ante csrf_failed", async () => {
    const harness = setup([jsonResponse({ code: "csrf_failed" }, 403), noContent()]);

    expect(await harness.client.publish(ASSET)).toEqual({ kind: "published" });
    expect(harness.refreshed).toBe(1);
    expect(harness.calls).toHaveLength(2);
  });

  it("si el CSRF sigue fallando, la sesión no sirve y no se reintenta más", async () => {
    const harness = setup([jsonResponse({ code: "csrf_failed" }, 403)]);

    expect(await harness.client.publish(ASSET)).toEqual({ kind: "failed", failure: { code: "csrf_failed" } });
    expect(harness.calls).toHaveLength(2);
  });
});
