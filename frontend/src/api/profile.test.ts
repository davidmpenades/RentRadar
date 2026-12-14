import { describe, expect, it } from "vitest";

import openapi from "../../../backend/openapi.json";
import { createProfileClient, profileSchema, type ProfileFetchInit } from "./profile";

const TIMEOUT_MS = 10_000;
const TOKEN_A = "a".repeat(32);
const TOKEN_B = "b".repeat(32);
const PROFILE_URL = "/api/v1/me/profile/";
const SKIP_URL = "/api/v1/me/profile/skip/";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

const csrfFailed = () => jsonResponse({ code: "csrf_failed" }, 403);
const noContent = () => new Response(null, { status: 204 });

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

type Call = { url: string; init: ProfileFetchInit };
type Responder = Response | Error | ((init: ProfileFetchInit, call: number) => Promise<Response>);

// Cada petición consume la siguiente respuesta; si se acaban, repite la última
function setup(
  responders: Responder[],
  cookies: () => string = () => `csrftoken=${TOKEN_A}`,
  onRefresh: () => void = () => undefined,
) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  let refreshed = 0;
  const client = createProfileClient({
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
    timeoutMs: TIMEOUT_MS,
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

function neverResponds(init: ProfileFetchInit): Promise<Response> {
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

const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe("esquema Zod frente a openapi.json", () => {
  const profile = openapi.components.schemas.Profile;

  it("tiene las mismas claves, obligatorias, y el mismo límite", () => {
    expect(Object.keys(profileSchema.shape)).toEqual(Object.keys(profile.properties));
    expect(profile.required).toEqual(["display_name"]);
    expect(profile.properties.display_name.maxLength).toBe(30);
  });

  it.each([
    ["vacío", ""],
    ["de 2 puntos de código", "ab"],
    ["de 30 puntos de código", "é".repeat(30)],
  ])("admite un alias %s", (_name, display_name) => {
    expect(profileSchema.safeParse({ display_name }).success).toBe(true);
  });

  it.each([
    ["sin alias", {}],
    ["de un punto de código", { display_name: "a" }],
    ["de 31 puntos de código", { display_name: "a".repeat(31) }],
    ["de 31 puntos de código con acentos", { display_name: "é".repeat(31) }],
    ["nulo", { display_name: null }],
    ["numérico", { display_name: 5 }],
    ["con una clave de más", { display_name: "Ana", email: "ana@example.com" }],
  ])("rechaza un perfil %s", (_name, body) => {
    expect(profileSchema.safeParse(body).success).toBe(false);
  });
});

describe("leer el perfil", () => {
  it("hace un GET del mismo origen, sin token ni cuerpo, y devuelve el alias", async () => {
    const { client, calls } = setup([jsonResponse({ display_name: "Ana" })]);

    expect(await client.getProfile()).toEqual({ kind: "loaded", displayName: "Ana" });

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(PROFILE_URL);
    expect(calls[0]?.init).toMatchObject({ method: "GET", credentials: "same-origin" });
    expect(calls[0]?.init.headers).toBeUndefined();
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it("un alias vacío es un perfil válido", async () => {
    const { client } = setup([jsonResponse({ display_name: "" })]);

    expect(await client.getProfile()).toEqual({ kind: "loaded", displayName: "" });
  });

  it.each([
    ["una clave de más", () => jsonResponse({ display_name: "Ana", email: "a@b.c" })],
    ["31 puntos de código", () => jsonResponse({ display_name: "a".repeat(31) })],
    ["un objeto vacío", () => jsonResponse({})],
    ["un Content-Type ajeno", () => new Response('{"display_name":"Ana"}', { headers: { "Content-Type": "text/html" } })],
    ["JSON roto", () => new Response('{"display_', { headers: { "Content-Type": "application/json" } })],
  ])("un 200 con %s es inválido", async (_name, respond) => {
    const { client } = setup([respond()]);

    expect(await client.getProfile()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 401 caduca la sesión sin leer el cuerpo", async () => {
    const { client } = setup([jsonResponse({ code: "not_authenticated" }, 401)]);

    expect(await client.getProfile()).toEqual({ kind: "expired" });
  });

  it.each([500, 502, 503, 504])("un %s es un fallo del servidor", async (status) => {
    const { client } = setup([jsonResponse({ code: "x" }, status)]);

    expect(await client.getProfile()).toEqual({ kind: "failed", reason: "server" });
  });

  it("un 403 de CSRF en una lectura no se reintenta", async () => {
    const harness = setup([csrfFailed()]);

    expect(await harness.client.getProfile()).toEqual({ kind: "failed", reason: "request" });

    expect(harness.calls).toHaveLength(1);
    expect(harness.refreshed).toBe(0);
  });

  it("un 429 en una lectura no es un límite de cambios", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 30 }, 429)]);

    expect(await client.getProfile()).toEqual({ kind: "failed", reason: "request" });
  });

  it("un TypeError de fetch es un fallo de red", async () => {
    const { client } = setup([new TypeError("Failed to fetch")]);

    expect(await client.getProfile()).toEqual({ kind: "failed", reason: "network" });
  });

  it("un cuerpo cortado es un fallo de red", async () => {
    const { client } = setup([bodyThatIsCutOff]);

    expect(await client.getProfile()).toEqual({ kind: "failed", reason: "network" });
  });

  it("espera 10 s, aborta la petición y falla por plazo", async () => {
    const { client, clock } = setup([neverResponds]);

    const pending = client.getProfile();
    await tick();
    clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(clock.pending).toBe(0);
  });

  it("un error que no es de red se propaga", async () => {
    const { client } = setup([new RangeError("fallo del código")]);

    await expect(client.getProfile()).rejects.toThrow(RangeError);
  });
});

describe("guardar el alias", () => {
  it("hace un PUT JSON con el token y devuelve el valor del servidor, no el enviado", async () => {
    const { client, calls } = setup([jsonResponse({ display_name: "Ana López" })]);

    expect(await client.saveDisplayName("  Ana   López ")).toEqual({ kind: "saved", displayName: "Ana López" });

    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe(PROFILE_URL);
    expect(calls[0]?.init).toMatchObject({ method: "PUT", credentials: "same-origin" });
    expect(calls[0]?.init.headers).toEqual({ "Content-Type": "application/json", "X-CSRFToken": TOKEN_A });
    expect(JSON.parse(calls[0]?.init.body ?? "")).toEqual({ display_name: "  Ana   López " });
  });

  it("sin una cookie de CSRF con la forma correcta no envía token", async () => {
    const { client, calls } = setup([jsonResponse({ display_name: "Ana" })], () => "csrftoken=corto");

    await client.saveDisplayName("Ana");

    expect(calls[0]?.init.headers).toEqual({ "Content-Type": "application/json" });
  });

  it.each([
    ["display_name_has_at_sign", "has_at_sign"],
    ["display_name_too_short", "too_short"],
    ["display_name_too_long", "too_long"],
    ["display_name_character_not_allowed", "character_not_allowed"],
    ["display_name_needs_letter", "needs_letter"],
    ["display_name_reserved", "reserved"],
    ["display_name_de_otra_version", "unknown"],
  ])("un 400 con %s es el rechazo %s", async (serverCode, code) => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { display_name: [serverCode] } }, 400)]);

    expect(await client.saveDisplayName("x")).toEqual({ kind: "rejected", code });
  });

  it("un 400 de forma (invalid_request) no es un motivo del alias", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_request" }, 400)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "request" });
  });

  it("un 400 con motivos sin ninguno para el alias es un rechazo desconocido", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { otro: ["x"] } }, 400)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "rejected", code: "unknown" });
  });

  it("un 429 cuenta los segundos del cuerpo y no los de la cabecera", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 1800 }, 429, { "Retry-After": "5" })]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "throttled", retryAfterSeconds: 1800 });
  });

  it.each([
    ["sin retry_after", { code: "throttled" }],
    ["con más de un día", { code: "throttled", retry_after: 86_401 }],
    ["con otro código", { code: "otra", retry_after: 30 }],
  ])("un 429 %s es inválido", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 429)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 413 es demasiado grande y no se lee", async () => {
    const { client } = setup([jsonResponse({ code: "payload_too_large" }, 413)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "tooLarge" });
  });

  it("un 401 caduca la sesión", async () => {
    const { client } = setup([jsonResponse({ code: "not_authenticated" }, 401)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "expired" });
  });

  it("un 200 con un perfil inválido es inválido y no se toma lo escrito", async () => {
    const { client } = setup([jsonResponse({ display_name: "a".repeat(31) })]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 500 es un fallo del servidor", async () => {
    const { client } = setup([jsonResponse({ code: "x" }, 500)]);

    expect(await client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "server" });
  });

  it("espera 10 s y falla por plazo con la petición abortada", async () => {
    const { client, clock, calls } = setup([neverResponds]);

    const pending = client.saveDisplayName("Ana");
    await tick();
    clock.advance(TIMEOUT_MS);

    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(calls[0]?.init.signal.aborted).toBe(true);
  });

  it("ante csrf_failed pregunta quién soy, relee la cookie y reintenta una sola vez", async () => {
    let cookie = `csrftoken=${TOKEN_A}`;
    const harness = setup([csrfFailed(), jsonResponse({ display_name: "Ana" })], () => cookie, () => {
      cookie = `csrftoken=${TOKEN_B}`;
    });

    expect(await harness.client.saveDisplayName("Ana")).toEqual({ kind: "saved", displayName: "Ana" });

    expect(harness.refreshed).toBe(1);
    expect(harness.calls).toHaveLength(2);
    expect(harness.calls[1]?.init.headers).toMatchObject({ "X-CSRFToken": TOKEN_B });
  });

  it("si el reintento vuelve a fallar por CSRF, es un fallo csrf", async () => {
    const harness = setup([csrfFailed()]);

    expect(await harness.client.saveDisplayName("Ana")).toEqual({ kind: "failed", reason: "csrf" });

    expect(harness.calls).toHaveLength(2);
    expect(harness.refreshed).toBe(1);
  });

  it("una señal ya abortada no llega a la red", async () => {
    const { client, calls } = setup([jsonResponse({ display_name: "Ana" })]);
    const controller = new AbortController();
    controller.abort();

    await expect(client.saveDisplayName("Ana", controller.signal)).rejects.toThrow();

    expect(calls).toHaveLength(0);
  });
});

describe("«Ahora no»", () => {
  it("hace un POST sin cuerpo con el token y un 204 es skipped", async () => {
    const { client, calls } = setup([noContent()]);

    expect(await client.skipDisplayNameProposal()).toEqual({ kind: "skipped" });

    expect(calls[0]?.url).toBe(SKIP_URL);
    expect(calls[0]?.init).toMatchObject({ method: "POST", credentials: "same-origin" });
    expect(calls[0]?.init.headers).toMatchObject({ "X-CSRFToken": TOKEN_A });
    expect(calls[0]?.init.body).toBeUndefined();
  });

  it("un 401 caduca la sesión", async () => {
    const { client } = setup([jsonResponse({ code: "not_authenticated" }, 401)]);

    expect(await client.skipDisplayNameProposal()).toEqual({ kind: "expired" });
  });

  it("un 200 no es el éxito del contrato", async () => {
    const { client } = setup([jsonResponse({})]);

    expect(await client.skipDisplayNameProposal()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("no tiene límite de cambios: un 429 es un fallo de la petición", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 30 }, 429)]);

    expect(await client.skipDisplayNameProposal()).toEqual({ kind: "failed", reason: "request" });
  });

  it("reintenta una vez ante csrf_failed", async () => {
    const harness = setup([csrfFailed(), noContent()]);

    expect(await harness.client.skipDisplayNameProposal()).toEqual({ kind: "skipped" });

    expect(harness.refreshed).toBe(1);
    expect(harness.calls).toHaveLength(2);
  });

  it("un TypeError de fetch es un fallo de red", async () => {
    const { client } = setup([new TypeError("Failed to fetch")]);

    expect(await client.skipDisplayNameProposal()).toEqual({ kind: "failed", reason: "network" });
  });
});
