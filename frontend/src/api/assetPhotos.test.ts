import { describe, expect, it } from "vitest";

import { createFakeClock } from "../testing/fakeClock";
import {
  createAssetPhotosClient,
  DELETE_TIMEOUT_MS,
  PROXY_THROTTLE_SECONDS,
  UPLOAD_TIMEOUT_MS,
  type UploadedPhoto,
} from "./assetPhotos";
import type { WriteFetchInit } from "./writeClient";

const ASSET = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const PHOTO = "7d444840-9dc0-41c4-a5c4-7b1f1c2f4a10";
const TOKEN = "a".repeat(32);
const ORIGINAL_NAME = "IMG_2043 casa de Ana, Calle Mayor 12.jpg";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

const csrfFailed = () => jsonResponse({ code: "csrf_failed" }, 403);
const created = (width = 1600, height = 1200) => jsonResponse({ id: PHOTO, width, height }, 201);
const noContent = () => new Response(null, { status: 204 });
const html = (status: number) => new Response("<html>", { status, headers: { "Content-Type": "text/html" } });

type Call = { url: string; init: WriteFetchInit };
type Responder = Response | Error | ((init: WriteFetchInit) => Promise<Response>);

function setup(responders: Responder[]) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  let refreshed = 0;
  const client = createAssetPhotosClient({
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

function prepared(width = 1600, height = 1200, blob: Blob = new Blob(["jpeg"], { type: "image/jpeg" })) {
  return { blob, width, height };
}

function neverResponds(init: WriteFetchInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal.addEventListener("abort", () => reject(init.signal.reason), { once: true });
  });
}

const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

function sentForm(call: Call | undefined): FormData {
  const body = call?.init.body;
  if (!(body instanceof FormData)) throw new Error("El cuerpo no es un FormData");
  return body;
}

describe("subir una foto", () => {
  it("hace un POST multipart a la ruta del bien con el token y las cookies del mismo origen", async () => {
    const { client, calls } = setup([created()]);

    await client.upload(ASSET, prepared());

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(`/api/v1/assets/${ASSET}/photos/`);
    expect(calls[0]?.init).toMatchObject({ method: "POST", credentials: "same-origin" });
    expect(calls[0]?.init.headers).toEqual({ "X-CSRFToken": TOKEN });
  });

  it("manda el JPEG con el nombre fijo photo.jpg y el recorte 0, 0, ancho, alto", async () => {
    const { client, calls } = setup([created(1200, 900)]);

    await client.upload(ASSET, prepared(1200, 900));

    const form = sentForm(calls[0]);
    const file = form.get("file");
    expect(file).toBeInstanceOf(File);
    expect((file as File).name).toBe("photo.jpg");
    expect((file as File).type).toBe("image/jpeg");
    expect(Object.fromEntries([...form.entries()].filter(([name]) => name !== "file"))).toEqual({
      crop_left: "0",
      crop_top: "0",
      crop_width: "1200",
      crop_height: "900",
    });
    expect([...form.keys()].sort()).toEqual(["crop_height", "crop_left", "crop_top", "crop_width", "file"]);
  });

  it("nunca manda el nombre original, aunque el blob sea un File con nombre", async () => {
    const original = new File(["jpeg"], ORIGINAL_NAME, { type: "image/jpeg" });
    const { client, calls } = setup([created()]);

    await client.upload(ASSET, prepared(1600, 1200, original));

    const form = sentForm(calls[0]);
    expect((form.get("file") as File).name).toBe("photo.jpg");
    const everything = [...form.entries()].map(([name, value]) => `${name}=${value instanceof File ? value.name : value}`).join("&");
    expect(everything).not.toContain("IMG_2043");
    expect(everything).not.toContain("Ana");
  });

  it("la foto subida sale de la respuesta validada", async () => {
    const { client } = setup([created(1600, 1200)]);

    const outcome = await client.upload(ASSET, prepared());

    expect(outcome).toEqual({
      kind: "uploaded",
      photo: { publicId: PHOTO, width: 1600, height: 1200 } satisfies UploadedPhoto,
    });
  });

  it.each([
    ["con una clave de más", { id: PHOTO, width: 1600, height: 1200, storage_key: "x" }],
    ["sin id", { width: 1600, height: 1200 }],
    ["con un id que no es un UUID", { id: "uno", width: 1600, height: 1200 }],
    ["más ancha que el contrato", { id: PHOTO, width: 1601, height: 1200 }],
    ["más estrecha que el contrato", { id: PHOTO, width: 399, height: 300 }],
    ["con un alto decimal", { id: PHOTO, width: 1600, height: 1200.5 }],
  ])("un 201 %s se guardó pero no se puede confirmar: desconocida", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 201)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "unknown" });
  });

  it("un 201 sin JSON también es desconocida", async () => {
    const { client } = setup([html(201)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "unknown" });
  });

  it.each([
    ["un id con otra forma", "../otro"],
    ["un id con mayúsculas", ASSET.toUpperCase()],
    ["un id vacío", ""],
  ])("%s es un error del código: no se envía", async (_name, assetId) => {
    const { client, calls } = setup([created()]);

    await expect(client.upload(assetId, prepared())).rejects.toThrow();
    expect(calls).toHaveLength(0);
  });

  it.each([
    ["con un blob que no es JPEG", prepared(1600, 1200, new Blob(["x"], { type: "image/png" }))],
    ["con un ancho fuera de rango", prepared(1604, 1203)],
    ["con un tamaño decimal", prepared(1600.5, 1200)],
    ["que no es 4:3", prepared(1600, 1000)],
  ])("una foto preparada %s es un error del código: no se envía", async (_name, photo) => {
    const { client, calls } = setup([created()]);

    await expect(client.upload(ASSET, photo)).rejects.toThrow();
    expect(calls).toHaveLength(0);
  });

  it("renueva la sesión y reintenta una vez ante csrf_failed, con el mismo cuerpo", async () => {
    const harness = setup([csrfFailed(), created()]);

    expect((await harness.client.upload(ASSET, prepared())).kind).toBe("uploaded");

    expect(harness.refreshed).toBe(1);
    expect(harness.calls).toHaveLength(2);
    expect(harness.calls[1]?.init.body).toBe(harness.calls[0]?.init.body);
  });

  it("si el CSRF sigue fallando, la sesión no sirve y no se reintenta más", async () => {
    const harness = setup([csrfFailed()]);

    expect(await harness.client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "csrf_failed" } });
    expect(harness.calls).toHaveLength(2);
  });
});

describe("el servidor rechaza la foto", () => {
  it.each([
    ["file", "file_required"],
    ["file", "file_too_many"],
    ["file", "file_too_large"],
    ["file", "file_corrupt"],
    ["file", "file_format_unsupported"],
    ["file", "file_unprocessable"],
    ["file", "image_too_large"],
    ["crop_width", "crop_required"],
    ["crop_left", "crop_not_integer"],
    ["crop_top", "crop_negative"],
    ["crop", "crop_outside_image"],
    ["crop", "crop_aspect_invalid"],
    ["crop", "crop_too_small"],
    ["crop_height", "field_repeated"],
    ["non_field", "field_unknown"],
    ["asset", "asset_id_invalid"],
  ])("un 400 con %s: %s da ese código", async (field, code) => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { [field]: [code] } }, 400)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code } });
  });

  it("con varios campos erróneos manda el primero que conoce", async () => {
    const { client } = setup([
      jsonResponse({ code: "invalid_fields", params: { crop: ["nuevo_codigo"], file: ["file_corrupt"] } }, 400),
    ]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "file_corrupt" } });
  });

  it.each([
    ["un código de campo que no conoce", { code: "invalid_fields", params: { file: ["file_nueva"] } }],
    ["invalid_request", { code: "invalid_request" }],
    ["bad_request", { code: "bad_request" }],
    ["invalid_fields sin parámetros", { code: "invalid_fields" }],
  ])("un 400 con %s es una causa sin reconocer", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 400)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "unrecognized" } });
  });

  it("un 400 sin JSON es una respuesta inválida", async () => {
    const { client } = setup([html(400)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });

  it("un 409 photo_limit_reached es el tope de fotos", async () => {
    const { client } = setup([jsonResponse({ code: "photo_limit_reached" }, 409)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "photo_limit_reached" } });
  });

  it("un 409 con otro código es una causa sin reconocer", async () => {
    const { client } = setup([jsonResponse({ code: "otra_cosa" }, 409)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "unrecognized" } });
  });

  it("un 404 es un bien que no se ve", async () => {
    const { client } = setup([jsonResponse({ code: "not_found" }, 404)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "not_found" } });
  });

  it("un 403 que no es de CSRF es un permiso", async () => {
    const { client } = setup([jsonResponse({ code: "forbidden" }, 403)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "forbidden" } });
  });

  it("un 401 es la sesión caducada, sin leer el cuerpo", async () => {
    const { client } = setup([jsonResponse({ code: "not_authenticated" }, 401)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "not_authenticated" } });
  });

  it.each([
    ["del proxy, con HTML", () => html(413)],
    ["de la API", () => jsonResponse({ code: "payload_too_large" }, 413)],
  ])("un 413 %s es demasiado grande", async (_name, respond) => {
    const { client } = setup([respond()]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "payload_too_large" } });
  });

  it("un 503 es el servicio ocupado", async () => {
    const { client } = setup([jsonResponse({ code: "service_busy" }, 503)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "service_busy" } });
  });

  it("un 503 del proxy sin JSON también", async () => {
    const { client } = setup([html(503)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "service_busy" } });
  });

  it("un 500 es un error del servidor", async () => {
    const { client } = setup([jsonResponse({ code: "internal_error" }, 500)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "internal_error" } });
  });

  it.each([502, 504])("un %i del proxy puede haber guardado la foto: desconocida", async (statusCode) => {
    const { client } = setup([html(statusCode)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "unknown" });
  });

  it.each([200, 202, 204, 302, 418])("un %i inesperado es una respuesta inválida", async (statusCode) => {
    const { client } = setup([new Response(null, { status: statusCode })]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });
});

describe("el límite de tasa", () => {
  it("un 429 de la API lleva su espera en el cuerpo y no en la cabecera", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 1234 }, 429, { "Retry-After": "5" })]);

    expect(await client.upload(ASSET, prepared())).toEqual({
      kind: "failed",
      failure: { code: "throttled", retryAfterSeconds: 1234 },
    });
  });

  it("un 429 del proxy sin cuerpo JSON espera 10 s fijos", async () => {
    const { client } = setup([html(429)]);

    expect(PROXY_THROTTLE_SECONDS).toBe(10);
    expect(await client.upload(ASSET, prepared())).toEqual({
      kind: "failed",
      failure: { code: "throttled", retryAfterSeconds: 10 },
    });
  });

  it("un 429 sin cuerpo ni tipo tampoco manda Retry-After", async () => {
    const { client } = setup([new Response(null, { status: 429 })]);

    expect(await client.upload(ASSET, prepared())).toEqual({
      kind: "failed",
      failure: { code: "throttled", retryAfterSeconds: 10 },
    });
  });

  it("un 429 de la API sin espera usa los 10 s", async () => {
    const { client } = setup([jsonResponse({ code: "throttled" }, 429)]);

    expect(await client.upload(ASSET, prepared())).toEqual({
      kind: "failed",
      failure: { code: "throttled", retryAfterSeconds: 10 },
    });
  });

  it.each([
    ["una espera de más de un día", { code: "throttled", retry_after: 86_401 }],
    ["otro código", { code: "otra_cosa", retry_after: 5 }],
    ["una forma inesperada", { mensaje: "calma" }],
  ])("un 429 con %s es una respuesta inválida", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 429)]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });
});

describe("respuesta perdida", () => {
  it("un fallo de red durante la subida es desconocida: pudo guardarse", async () => {
    const { client } = setup([new TypeError("Failed to fetch")]);

    expect(await client.upload(ASSET, prepared())).toEqual({ kind: "unknown" });
  });

  it("el plazo vencido tras enviar es desconocida", async () => {
    const harness = setup([neverResponds]);

    const pending = harness.client.upload(ASSET, prepared());
    await tick();
    harness.clock.advance(UPLOAD_TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "unknown" });
    expect(harness.clock.pending).toBe(0);
  });

  it("el plazo de subida no se agota antes de tiempo", async () => {
    const harness = setup([neverResponds]);

    const pending = harness.client.upload(ASSET, prepared());
    await tick();
    harness.clock.advance(UPLOAD_TIMEOUT_MS - 1);
    await tick();

    expect(harness.clock.pending).toBe(1);
    harness.clock.advance(1);
    expect(await pending).toEqual({ kind: "unknown" });
  });

  it("nunca reintenta sola: un fallo de red hace una sola petición", async () => {
    const harness = setup([new TypeError("Failed to fetch")]);

    await harness.client.upload(ASSET, prepared());

    expect(harness.calls).toHaveLength(1);
  });

  it("un error que no es de red es del código y se propaga", async () => {
    const { client } = setup([new RangeError("fallo del código")]);

    await expect(client.upload(ASSET, prepared())).rejects.toThrow("fallo del código");
  });
});

describe("borrar una foto", () => {
  it("hace un DELETE a la ruta de la foto, con el token y sin cuerpo", async () => {
    const { client, calls } = setup([noContent()]);

    expect(await client.remove(ASSET, PHOTO)).toEqual({ kind: "deleted" });

    expect(calls[0]?.url).toBe(`/api/v1/assets/${ASSET}/photos/${PHOTO}/`);
    expect(calls[0]?.init).toMatchObject({ method: "DELETE", credentials: "same-origin", headers: { "X-CSRFToken": TOKEN } });
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it.each([
    ["../x", PHOTO],
    [ASSET, "../x"],
    [ASSET, ""],
  ])("los ids %s y %s con otra forma son un error del código: no se envía", async (assetId, photoId) => {
    const { client, calls } = setup([noContent()]);

    await expect(client.remove(assetId, photoId)).rejects.toThrow();
    expect(calls).toHaveLength(0);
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

    expect(await client.remove(ASSET, PHOTO)).toEqual({ kind: "failed", failure: { code } });
  });

  it("un 429 del proxy sin JSON espera 10 s", async () => {
    const { client } = setup([html(429)]);

    expect(await client.remove(ASSET, PHOTO)).toEqual({
      kind: "failed",
      failure: { code: "throttled", retryAfterSeconds: 10 },
    });
  });

  it("un 400 es una causa sin reconocer o una respuesta inválida según traiga código", async () => {
    expect(await setup([jsonResponse({ code: "invalid_parameters", params: { photo_id: "photo_id_invalid" } }, 400)]).client.remove(ASSET, PHOTO)).toEqual({
      kind: "failed",
      failure: { code: "photo_id_invalid" },
    });
    expect(await setup([html(400)]).client.remove(ASSET, PHOTO)).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });

  it("sin red o con el plazo vencido es un fallo que se puede reintentar", async () => {
    expect(await setup([new TypeError("Failed to fetch")]).client.remove(ASSET, PHOTO)).toEqual({
      kind: "failed",
      failure: { code: "network" },
    });

    const harness = setup([neverResponds]);
    const pending = harness.client.remove(ASSET, PHOTO);
    await tick();
    harness.clock.advance(DELETE_TIMEOUT_MS);
    expect(await pending).toEqual({ kind: "failed", failure: { code: "timeout" } });
  });

  it("renueva la sesión y reintenta una vez ante csrf_failed", async () => {
    const harness = setup([csrfFailed(), noContent()]);

    expect(await harness.client.remove(ASSET, PHOTO)).toEqual({ kind: "deleted" });
    expect(harness.refreshed).toBe(1);
  });

  it("un estado inesperado es una respuesta inválida", async () => {
    const { client } = setup([new Response("{}", { status: 200, headers: { "Content-Type": "application/json" } })]);

    expect(await client.remove(ASSET, PHOTO)).toEqual({ kind: "failed", failure: { code: "invalid_response" } });
  });
});
