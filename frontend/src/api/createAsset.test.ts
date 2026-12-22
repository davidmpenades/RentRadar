import { describe, expect, it } from "vitest";

import { createFakeClock } from "../testing/fakeClock";
import { CREATE_TIMEOUT_MS, createAssetClient, type NewAsset } from "./createAsset";
import type { WriteFetchInit } from "./writeClient";

const ID = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const TOKEN = "a".repeat(32);

const BODY: NewAsset = {
  category: "kayak",
  title: "Kayak doble",
  description: "Un kayak de dos plazas en buen estado.",
  price: "12.50",
  price_unit: "day",
  privacy_radius: 1000,
  latitude: 40.123456,
  longitude: -3.654321,
};

const json = (body: unknown, status: number) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const html = (status: number) => new Response("<html>", { status, headers: { "Content-Type": "text/html" } });

type Responder = Response | Error | ((init: WriteFetchInit) => Promise<Response>);

function setup(responder: Responder) {
  const clock = createFakeClock();
  const calls: { url: string; init: WriteFetchInit }[] = [];
  const client = createAssetClient({
    fetch: (url, init) => {
      calls.push({ url, init });
      if (responder instanceof Error) return Promise.reject(responder);
      if (typeof responder === "function") return responder(init);
      return Promise.resolve(responder.clone());
    },
    readCookies: () => `csrftoken=${TOKEN}`,
    refreshSession: () => Promise.resolve(),
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
  });
  return { clock, calls, client };
}

const failed = (code: string, extra: object = {}) => ({ kind: "failed", failure: { code, ...extra } });

describe("el alta de un bien", () => {
  it("envía el cuerpo en JSON con el token y devuelve el id", async () => {
    const { client, calls } = setup(json({ public_id: ID }, 201));

    expect(await client.create(BODY)).toEqual({ kind: "created", publicId: ID });

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe("/api/v1/assets/");
    expect(calls[0]?.init).toMatchObject({
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": TOKEN, "Content-Type": "application/json" },
    });
    expect(JSON.parse(String(calls[0]?.init.body))).toEqual(BODY);
  });

  it("las coordenadas viajan solo en el cuerpo", async () => {
    const { client, calls } = setup(json({ public_id: ID }, 201));

    await client.create(BODY);

    expect(calls[0]?.url).not.toContain("40.123456");
    expect(JSON.stringify(calls[0]?.init.headers)).not.toContain("40.123456");
  });

  it.each([
    ["un id que no es un UUID", json({ public_id: "../x" }, 201)],
    ["una clave de más", json({ public_id: ID, extra: 1 }, 201)],
    ["HTML", html(201)],
  ])("un 201 con %s no se da por bueno", async (_name, response) => {
    const { client } = setup(response);

    expect(await client.create(BODY)).toEqual(failed("invalid_response"));
  });

  it("un 400 de campos devuelve los códigos por campo", async () => {
    const params = { title: ["title_too_short"], price: ["price_invalid", "price_out_of_range"] };
    const { client } = setup(json({ code: "invalid_fields", params }, 400));

    expect(await client.create(BODY)).toEqual(failed("invalid_fields", { fields: params }));
  });

  it("un parámetro suelto también llega como lista", async () => {
    const { client } = setup(json({ code: "invalid_fields", params: { location: "location_invalid" } }, 400));

    expect(await client.create(BODY)).toEqual(failed("invalid_fields", { fields: { location: ["location_invalid"] } }));
  });

  it.each([
    [json({ code: "invalid_request" }, 400), "unrecognized"],
    [json({ code: "not_authenticated" }, 401), "not_authenticated"],
    [json({ code: "permission_denied" }, 403), "forbidden"],
    [json({ code: "csrf_failed" }, 403), "csrf_failed"],
    [json({ code: "asset_limit_reached" }, 409), "asset_limit_reached"],
    [json({ code: "other" }, 409), "unrecognized"],
    [json({ code: "payload_too_large" }, 413), "payload_too_large"],
    [html(503), "service_busy"],
    [html(500), "internal_error"],
    [html(200), "invalid_response"],
  ])("clasifica la respuesta como %s", async (response, code) => {
    const { client } = setup(response);

    expect(await client.create(BODY)).toEqual(failed(code));
  });

  it("el 429 de la aplicación lleva su espera y el del proxy, sin JSON, diez segundos", async () => {
    const app = setup(json({ code: "throttled", retry_after: 42 }, 429));
    const proxy = setup(html(429));

    expect(await app.client.create(BODY)).toEqual(failed("throttled", { retryAfterSeconds: 42 }));
    expect(await proxy.client.create(BODY)).toEqual(failed("throttled", { retryAfterSeconds: 10 }));
  });

  it("sin red o con el plazo vencido lo dice y no repite solo", async () => {
    const offline = setup(new TypeError("sin red"));
    expect(await offline.client.create(BODY)).toEqual(failed("network"));
    expect(offline.calls).toHaveLength(1);

    const slow = setup(
      (init) => new Promise((_resolve, reject) => init.signal.addEventListener("abort", () => reject(init.signal.reason))),
    );
    const pending = slow.client.create(BODY);
    await new Promise((resolve) => setTimeout(resolve, 0));
    slow.clock.advance(CREATE_TIMEOUT_MS);
    expect(await pending).toEqual(failed("timeout"));
  });
});
