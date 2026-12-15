import { describe, expect, it } from "vitest";

import openapi from "../../../backend/openapi.json";
import {
  conversationListItemSchema,
  conversationPageSchema,
  conversationSchema,
  createMessagingClient,
  lastMessageSchema,
  MAX_INBOX_PAGE,
  MAX_MESSAGE_PAGE,
  messagePageSchema,
  messageSchema,
  publicIdSchema,
  unreadCountSchema,
} from "./messaging";
import type { SessionFetchInit } from "./session";

const TIMEOUT_MS = 10_000;
const TOKEN_A = "a".repeat(32);
const TOKEN_B = "b".repeat(32);
const CONVERSATION_ID = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";
const ASSET_ID = "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11";
const MESSAGE_ID = "0c7a4d1e-3b52-4e6f-8d21-9a8b7c6d5e4f";
const CLIENT_ID = "2d9f3b1a-7c64-4a8e-b0d5-1e2f3a4b5c6d";
const CURSOR = `1796000000123456.${CONVERSATION_ID}`;

type Json = Record<string, unknown>;

function uuid(): string {
  return crypto.randomUUID();
}

function asset(overrides: Json = {}): Json {
  return {
    id: ASSET_ID,
    title: "Kayak doble",
    category_slug: "kayak",
    photo_id: uuid(),
    availability: "available",
    ...overrides,
  };
}

function conversation(overrides: Json = {}): Json {
  return { id: CONVERSATION_ID, role: "interested", other_display_name: null, other_party_deleted: false, asset: asset(), ...overrides };
}

function lastMessage(overrides: Json = {}): Json {
  return { preview: "Hola, ¿sigue libre?", created_at: "2026-12-11T10:15:00.123456+01:00", from_me: true, ...overrides };
}

function listItem(overrides: Json = {}): Json {
  return {
    ...conversation({ id: uuid() }),
    activity_at: "2026-12-11T10:15:00.123456+01:00",
    unread_count: 2,
    last_message: lastMessage(),
    ...overrides,
  };
}

function message(overrides: Json = {}): Json {
  return { id: uuid(), text: "Hola", created_at: "2026-12-11T09:15:00Z", from_me: false, ...overrides };
}

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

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

type Call = { url: string; init: SessionFetchInit };
type Responder = Response | Error | ((init: SessionFetchInit, call: number) => Promise<Response>);

// Cada petición consume la siguiente respuesta; si se acaban, repite la última
function setup(
  responders: Responder[] = [jsonResponse({})],
  cookies: () => string = () => `csrftoken=${TOKEN_A}`,
  onRefresh: () => void = () => undefined,
) {
  const clock = createFakeClock();
  const calls: Call[] = [];
  let refreshed = 0;
  const client = createMessagingClient({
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

function neverResponds(init: SessionFetchInit): Promise<Response> {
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

async function rejection(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("La promesa se esperaba rechazada");
}

const tick = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe("esquemas Zod frente a openapi.json", () => {
  const schemas = openapi.components.schemas;

  function keysOf(shape: object): string[] {
    return Object.keys(shape).sort();
  }

  const pairs = [
    ["Conversation", conversationSchema],
    ["ConversationListItem", conversationListItemSchema],
    ["ConversationPage", conversationPageSchema],
    ["LastMessage", lastMessageSchema],
    ["Message", messageSchema],
    ["MessagePage", messagePageSchema],
    ["UnreadCount", unreadCountSchema],
  ] as const;

  it.each(pairs)("%s tiene las mismas claves, todas obligatorias", (name, schema) => {
    const component = schemas[name];
    expect(keysOf(schema.shape)).toEqual(keysOf(component.properties));
    expect(keysOf(schema.shape)).toEqual([...component.required].sort());
  });

  it("el bien de una conversación tiene las mismas claves que ConversationAsset", () => {
    const component = schemas.ConversationAsset;
    expect(keysOf(conversationSchema.shape.asset.unwrap().shape)).toEqual(keysOf(component.properties));
    expect(keysOf(conversationSchema.shape.asset.unwrap().shape)).toEqual([...component.required].sort());
  });

  it("los topes de las páginas son los del contrato", () => {
    expect(MAX_INBOX_PAGE).toBe(schemas.ConversationPage.properties.results.maxItems);
    expect(MAX_MESSAGE_PAGE).toBe(schemas.MessagePage.properties.results.maxItems);
  });

  it("cada operación del cliente existe en el contrato con su método", () => {
    const { paths } = openapi;
    expect(paths["/api/v1/conversations/"].post.operationId).toBe("openConversation");
    expect(paths["/api/v1/conversations/"].get.operationId).toBe("listConversations");
    expect(paths["/api/v1/conversations/{conversation_id}/"].get.operationId).toBe("getConversation");
    expect(paths["/api/v1/conversations/{conversation_id}/messages/"].get.operationId).toBe("listMessages");
    expect(paths["/api/v1/conversations/{conversation_id}/messages/"].post.operationId).toBe("sendMessage");
    expect(paths["/api/v1/conversations/{conversation_id}/read/"].post.operationId).toBe("markConversationRead");
    expect(paths["/api/v1/me/unread-conversations/"].get.operationId).toBe("getUnreadConversationCount");
  });
});

describe("esquemas de respuesta", () => {
  it("un mensaje válido pasa tal cual", () => {
    const body = message();
    expect(messageSchema.safeParse(body).success).toBe(true);
  });

  // Mutación M6: con z.object en lugar de z.strictObject este caso pasaría
  it("un mensaje con sender_id de más es inválido", () => {
    expect(messageSchema.safeParse(message({ sender_id: 7 })).success).toBe(false);
  });

  it.each([
    ["client_id", { client_id: CLIENT_ID }],
    ["read_at", { read_at: null }],
    ["owner_id", { owner_id: 3 }],
    ["email", { email: "a@b.es" }],
  ])("un mensaje con %s de más es inválido", (_name, extra) => {
    expect(messageSchema.safeParse(message(extra)).success).toBe(false);
  });

  it.each([
    ["sin texto", message({ text: undefined })],
    ["sin id", message({ id: undefined })],
    ["sin from_me", message({ from_me: undefined })],
    ["sin created_at", message({ created_at: undefined })],
    ["texto vacío", message({ text: "" })],
    ["texto de 2001 caracteres", message({ text: "a".repeat(2001) })],
    ["texto de 2001 emojis", message({ text: "😀".repeat(2001) })],
    ["texto que no es texto", message({ text: 3 })],
    ["id que no es un UUID", message({ id: "uno" })],
    ["id en mayúsculas", message({ id: uuid().toUpperCase() })],
    ["from_me como texto", message({ from_me: "true" })],
    ["created_at que no es una fecha", message({ created_at: "ayer" })],
    ["created_at sin zona", message({ created_at: "2026-12-11T10:15:00" })],
  ])("un mensaje %s es inválido", (_name, body) => {
    expect(messageSchema.safeParse(body).success).toBe(false);
  });

  it.each([
    ["2000 caracteres", "a".repeat(2000)],
    ["2000 emojis (4000 unidades UTF-16)", "😀".repeat(2000)],
    ["con saltos de línea", "uno\ndos"],
    ["con etiquetas, tal cual", "<b>x</b>"],
  ])("un mensaje de %s es válido", (_name, text) => {
    expect(messageSchema.safeParse(message({ text })).success).toBe(true);
  });

  it("la fecha admite Z, desfase y fracciones", () => {
    for (const created_at of ["2026-12-11T10:15:00Z", "2026-12-11T10:15:00.5+01:00", "2026-12-11T10:15:00.123456Z"]) {
      expect(messageSchema.safeParse(message({ created_at })).success).toBe(true);
    }
  });

  it("una conversación válida pasa, también con la foto nula", () => {
    expect(conversationSchema.safeParse(conversation()).success).toBe(true);
    expect(conversationSchema.safeParse(conversation({ asset: asset({ photo_id: null }) })).success).toBe(true);
  });

  it("el alias de la otra parte puede ser texto de 2 a 30 puntos de código o nulo", () => {
    for (const alias of [null, "Ana", "ab", "a".repeat(30), "é".repeat(30)]) {
      expect(conversationSchema.safeParse(conversation({ other_display_name: alias })).success).toBe(true);
      expect(conversationListItemSchema.safeParse(listItem({ other_display_name: alias })).success).toBe(true);
    }
  });

  it.each([
    ["ausente", undefined],
    ["vacío", ""],
    ["de un punto de código", "a"],
    ["de 31 puntos de código", "a".repeat(31)],
    ["de 31 puntos de código con acentos", "é".repeat(31)],
    ["un número", 5],
    ["un booleano", false],
    ["una lista", ["Ana"]],
  ])("un alias de la otra parte %s es inválido en la conversación y en la bandeja", (_name, alias) => {
    expect(conversationSchema.safeParse(conversation({ other_display_name: alias })).success).toBe(false);
    expect(conversationListItemSchema.safeParse(listItem({ other_display_name: alias })).success).toBe(false);
  });

  it.each([
    ["con un campo de más", conversation({ owner_id: 4 })],
    ["con un campo de más en el bien", conversation({ asset: asset({ owner_id: 4 }) })],
    ["con un papel desconocido", conversation({ role: "admin" })],
    ["sin papel", conversation({ role: undefined })],
    ["sin bien", conversation({ asset: undefined })],
    ["con la foto como texto libre", conversation({ asset: asset({ photo_id: "x" }) })],
    ["con un título en blanco", conversation({ asset: asset({ title: "  " }) })],
    ["con una categoría vacía", conversation({ asset: asset({ category_slug: "" }) })],
    ["con una disponibilidad desconocida", conversation({ asset: asset({ availability: "sold" }) })],
    ["de interesado con la disponibilidad del propietario (active)", conversation({ asset: asset({ availability: "active" }) })],
    ["de interesado con la disponibilidad del propietario (paused)", conversation({ asset: asset({ availability: "paused" }) })],
    ["de propietario con la disponibilidad del interesado (available)", conversation({ role: "owner", asset: asset({ availability: "available" }) })],
    ["de propietario con la disponibilidad del interesado (unavailable)", conversation({ role: "owner", asset: asset({ availability: "unavailable" }) })],
  ])("una conversación %s es inválida", (_name, body) => {
    expect(conversationSchema.safeParse(body).success).toBe(false);
  });

  it.each([
    ["interesado", "available"],
    ["interesado", "unavailable"],
    ["propietario", "active"],
    ["propietario", "paused"],
  ])("el %s admite %s", (name, availability) => {
    const role = name === "interesado" ? "interested" : "owner";
    expect(conversationSchema.safeParse(conversation({ role, asset: asset({ availability }) })).success).toBe(true);
  });

  it("la otra parte eliminada va sin alias, y el bien puede faltar solo si era la propietaria", () => {
    const gone = { other_party_deleted: true, other_display_name: null };

    expect(conversationSchema.safeParse(conversation({ ...gone, asset: null })).success).toBe(true);
    expect(conversationListItemSchema.safeParse(listItem({ ...gone, asset: null })).success).toBe(true);
    // La superviviente propietaria conserva el bien
    expect(conversationSchema.safeParse(conversation({ ...gone, role: "owner", asset: asset({ availability: "active" }) })).success).toBe(true);
  });

  it.each([
    ["sin la marca de la otra parte (la forma anterior)", { other_party_deleted: undefined }],
    ["con la marca como texto", { other_party_deleted: "false" }],
    ["con la marca nula", { other_party_deleted: null }],
    ["con alias aunque la otra parte esté eliminada", { other_party_deleted: true, other_display_name: "Ana" }],
    ["sin bien con la otra parte viva", { other_party_deleted: false, asset: null }],
    ["sin bien y con el papel de propietario", { other_party_deleted: true, role: "owner", asset: null }],
  ])("una conversación %s es inválida", (_name, overrides) => {
    expect(conversationSchema.safeParse(conversation(overrides)).success).toBe(false);
    expect(conversationListItemSchema.safeParse(listItem(overrides)).success).toBe(false);
  });

  it("un elemento de la bandeja válido pasa", () => {
    expect(conversationListItemSchema.safeParse(listItem()).success).toBe(true);
  });

  it.each([
    ["con un campo de más", listItem({ sender_id: 1 })],
    ["sin contador", listItem({ unread_count: undefined })],
    ["con contador negativo", listItem({ unread_count: -1 })],
    ["con contador fraccionario", listItem({ unread_count: 1.5 })],
    ["con contador como texto", listItem({ unread_count: "2" })],
    ["sin last_message", listItem({ last_message: undefined })],
    ["con last_message nulo (una conversación sin mensajes no se lista)", listItem({ last_message: null })],
    ["con vista previa de 121 caracteres", listItem({ last_message: lastMessage({ preview: "a".repeat(121) }) })],
    ["con vista previa vacía", listItem({ last_message: lastMessage({ preview: "" }) })],
    ["con un campo de más en el último mensaje", listItem({ last_message: lastMessage({ id: uuid() }) })],
    ["con activity_at que no es una fecha", listItem({ activity_at: "hoy" })],
    ["con la disponibilidad que no casa con el papel", listItem({ role: "owner" })],
  ])("un elemento de la bandeja %s es inválido", (_name, body) => {
    expect(conversationListItemSchema.safeParse(body).success).toBe(false);
  });

  it("una vista previa de 120 puntos de código es válida, también de emojis", () => {
    for (const preview of ["a".repeat(120), "😀".repeat(120)]) {
      expect(
        conversationListItemSchema.safeParse(listItem({ last_message: lastMessage({ preview }) })).success,
      ).toBe(true);
    }
  });

  it("la página de la bandeja admite 30 elementos y un cursor, o ninguno", () => {
    const results = Array.from({ length: MAX_INBOX_PAGE }, () => listItem());
    expect(conversationPageSchema.safeParse({ results, next_cursor: CURSOR }).success).toBe(true);
    expect(conversationPageSchema.safeParse({ results: [], next_cursor: null }).success).toBe(true);
  });

  it.each([
    ["31 elementos", { results: Array.from({ length: MAX_INBOX_PAGE + 1 }, () => listItem()), next_cursor: null }],
    ["ids repetidos", { results: [listItem({ id: CONVERSATION_ID }), listItem({ id: CONVERSATION_ID })], next_cursor: null }],
    ["sin cursor", { results: [] }],
    ["un cursor mal formado", { results: [], next_cursor: "abc" }],
    ["un cursor de más de 60 caracteres", { results: [], next_cursor: `${CURSOR}${CURSOR}` }],
    ["un cursor vacío", { results: [], next_cursor: "" }],
    ["un campo de más", { results: [], next_cursor: null, total: 0 }],
  ])("la página de la bandeja con %s es inválida", (_name, body) => {
    expect(conversationPageSchema.safeParse(body).success).toBe(false);
  });

  it("la página de mensajes admite 50 y rechaza 51, repetidos y campos de más", () => {
    const fifty = Array.from({ length: MAX_MESSAGE_PAGE }, () => message());
    expect(messagePageSchema.safeParse({ results: fifty, has_more: true }).success).toBe(true);
    expect(messagePageSchema.safeParse({ results: [...fifty, message()], has_more: true }).success).toBe(false);
    expect(
      messagePageSchema.safeParse({ results: [message({ id: MESSAGE_ID }), message({ id: MESSAGE_ID })], has_more: false })
        .success,
    ).toBe(false);
    expect(messagePageSchema.safeParse({ results: [], has_more: false, next_cursor: null }).success).toBe(false);
    expect(messagePageSchema.safeParse({ results: [] }).success).toBe(false);
  });

  it("el contador admite 0 y enteros, y rechaza lo demás", () => {
    expect(unreadCountSchema.safeParse({ unread_conversations: 0 }).success).toBe(true);
    for (const body of [
      { unread_conversations: -1 },
      { unread_conversations: 1.5 },
      { unread_conversations: "1" },
      { unread_conversations: 1, extra: 1 },
      {},
    ]) {
      expect(unreadCountSchema.safeParse(body).success).toBe(false);
    }
  });

  it("el identificador público es un UUID v4 en minúsculas", () => {
    expect(publicIdSchema.safeParse(CONVERSATION_ID).success).toBe(true);
    for (const value of [CONVERSATION_ID.toUpperCase(), "uno", "", 3, null]) {
      expect(publicIdSchema.safeParse(value).success).toBe(false);
    }
  });
});

describe("las peticiones", () => {
  it("abrir: POST con el CSRF, JSON y el bien en el cuerpo", async () => {
    const { client, calls } = setup([jsonResponse(conversation(), 201)]);
    await client.openConversation(ASSET_ID);
    expect(calls).toHaveLength(1);
    expect(calls[0]?.url).toBe("/api/v1/conversations/");
    expect(calls[0]?.init.method).toBe("POST");
    expect(calls[0]?.init.credentials).toBe("same-origin");
    expect(calls[0]?.init.headers).toEqual({ "Content-Type": "application/json", "X-CSRFToken": TOKEN_A });
    expect(JSON.parse(calls[0]?.init.body ?? "")).toEqual({ asset_id: ASSET_ID });
  });

  it("enviar: POST con client_id y text en el cuerpo, sin recortar el texto", async () => {
    const { client, calls } = setup([jsonResponse(message(), 201)]);
    await client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "  hola\n" });
    expect(calls[0]?.url).toBe(`/api/v1/conversations/${CONVERSATION_ID}/messages/`);
    expect(calls[0]?.init.method).toBe("POST");
    expect(JSON.parse(calls[0]?.init.body ?? "")).toEqual({ client_id: CLIENT_ID, text: "  hola\n" });
  });

  it("marcar leído: POST con up_to", async () => {
    const { client, calls } = setup([jsonResponse({ unread_conversations: 0 })]);
    await client.markConversationRead(CONVERSATION_ID, MESSAGE_ID);
    expect(calls[0]?.url).toBe(`/api/v1/conversations/${CONVERSATION_ID}/read/`);
    expect(calls[0]?.init.method).toBe("POST");
    expect(JSON.parse(calls[0]?.init.body ?? "")).toEqual({ up_to: MESSAGE_ID });
  });

  it("las lecturas son GET con las cookies del mismo origen, sin cuerpo ni cabeceras", async () => {
    const { client, calls } = setup([jsonResponse({ results: [], next_cursor: null })]);
    await client.listConversations();
    await client.getConversation(CONVERSATION_ID);
    await client.listMessages(CONVERSATION_ID);
    await client.getUnreadCount();
    expect(calls.map((call) => call.url)).toEqual([
      "/api/v1/conversations/",
      `/api/v1/conversations/${CONVERSATION_ID}/`,
      `/api/v1/conversations/${CONVERSATION_ID}/messages/`,
      "/api/v1/me/unread-conversations/",
    ]);
    for (const call of calls) {
      expect(call.init.method).toBe("GET");
      expect(call.init.credentials).toBe("same-origin");
      expect(call.init.headers).toBeUndefined();
      expect(call.init.body).toBeUndefined();
    }
  });

  it("la bandeja pide el cursor codificado; los mensajes, before y limit", async () => {
    const { client, calls } = setup([jsonResponse({ results: [], next_cursor: null })]);
    await client.listConversations({ cursor: CURSOR });
    await client.listMessages(CONVERSATION_ID, { before: MESSAGE_ID, limit: 50 });
    await client.listMessages(CONVERSATION_ID, { limit: 5 });
    expect(calls[0]?.url).toBe(`/api/v1/conversations/?cursor=${encodeURIComponent(CURSOR)}`);
    expect(calls[1]?.url).toBe(`/api/v1/conversations/${CONVERSATION_ID}/messages/?before=${MESSAGE_ID}&limit=50`);
    expect(calls[2]?.url).toBe(`/api/v1/conversations/${CONVERSATION_ID}/messages/?limit=5`);
  });

  it("un id raro no se cuela en la ruta: se codifica", async () => {
    const { client, calls } = setup([jsonResponse(conversation())]);
    await client.getConversation("../me/assets?x=1#y");
    expect(calls[0]?.url).toBe(`/api/v1/conversations/${encodeURIComponent("../me/assets?x=1#y")}/`);
  });

  it("sin un token CSRF con la forma correcta, la escritura no lo manda", async () => {
    const { client, calls } = setup([jsonResponse(conversation(), 201)], () => "csrftoken=corto");
    await client.openConversation(ASSET_ID);
    expect(calls[0]?.init.headers).toEqual({ "Content-Type": "application/json" });
  });
});

describe("abrir una conversación", () => {
  it("201 es creada y 200 es reabierta, con la conversación validada", async () => {
    const body = conversation();
    expect(await setup([jsonResponse(body, 201)]).client.openConversation(ASSET_ID)).toEqual({
      kind: "created",
      conversation: body,
    });
    expect(await setup([jsonResponse(body, 200)]).client.openConversation(ASSET_ID)).toEqual({
      kind: "reopened",
      conversation: body,
    });
  });

  it.each([201, 200])("un %i con una conversación inválida es una respuesta inválida", async (status) => {
    const { client } = setup([jsonResponse(conversation({ owner_id: 3 }), status)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("400 con asset_is_own da el motivo", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { asset_id: ["asset_is_own"] } }, 400)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "rejected", codes: ["asset_is_own"] });
  });

  it("400 con asset_id_invalid da el motivo", async () => {
    const { client } = setup([
      jsonResponse({ code: "invalid_fields", params: { asset_id: ["asset_id_invalid"] } }, 400),
    ]);
    expect(await client.openConversation("x")).toEqual({ kind: "rejected", codes: ["asset_id_invalid"] });
  });

  it("400 con un motivo desconocido lo conserva como unknown", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { asset_id: ["nuevo"] } }, 400)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "rejected", codes: ["unknown"] });
  });

  it.each([
    ["sin params", { code: "invalid_fields" }],
    ["con params vacíos", { code: "invalid_fields", params: {} }],
    ["con una lista vacía", { code: "invalid_fields", params: { asset_id: [] } }],
    ["con params que no son listas", { code: "invalid_fields", params: { asset_id: "asset_is_own" } }],
  ])("400 invalid_fields %s es una respuesta inválida", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 400)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("400 invalid_request (JSON mal formado) es una petición rechazada sin motivo", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_request" }, 400)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "request" });
  });

  it("404 es no encontrada, sin leer el cuerpo", async () => {
    const response = jsonResponse({ code: "not_found" }, 404);
    const { client } = setup([() => Promise.resolve(response)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "notFound" });
    expect(response.bodyUsed).toBe(false);
  });

  it("401 es sesión caducada, sin leer el cuerpo", async () => {
    const response = jsonResponse({ code: "not_authenticated" }, 401);
    const { client } = setup([() => Promise.resolve(response)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "expired" });
    expect(response.bodyUsed).toBe(false);
  });

  it("413 es un cuerpo demasiado grande, sin leerlo", async () => {
    const response = jsonResponse({ code: "payload_too_large" }, 413);
    const { client } = setup([() => Promise.resolve(response)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "tooLarge" });
    expect(response.bodyUsed).toBe(false);
  });

  it.each([500, 502, 503])("%i es un fallo del servidor, sin leer el cuerpo", async (status) => {
    const response = jsonResponse({ code: "x" }, status);
    const { client } = setup([() => Promise.resolve(response)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "server" });
    expect(response.bodyUsed).toBe(false);
  });

  it("429 trae los segundos del cuerpo y no los de la cabecera", async () => {
    const { client } = setup([jsonResponse({ code: "throttled", retry_after: 3600 }, 429, { "Retry-After": "5" })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "throttled", retryAfterSeconds: 3600 });
  });

  it.each([
    ["sin retry_after", { code: "throttled" }],
    ["con retry_after 0", { code: "throttled", retry_after: 0 }],
    ["con retry_after negativo", { code: "throttled", retry_after: -4 }],
    ["con retry_after fraccionario", { code: "throttled", retry_after: 1.5 }],
    ["con retry_after de más de un día", { code: "throttled", retry_after: 86_401 }],
    ["con otro código", { code: "otra_cosa", retry_after: 4 }],
  ])("429 %s es una respuesta inválida", async (_name, body) => {
    const { client } = setup([jsonResponse(body, 429)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("429 sin JSON es una respuesta inválida", async () => {
    const { client } = setup([new Response("<html>", { status: 429, headers: { "Content-Type": "text/html" } })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it.each([403, 405, 418, 422])("%i con un error válido es una petición rechazada", async (status) => {
    const { client } = setup([jsonResponse({ code: "forbidden" }, status)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "request" });
  });

  it("un 4xx sin un error válido es una respuesta inválida", async () => {
    const { client } = setup([new Response("nope", { status: 418, headers: { "Content-Type": "text/plain" } })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 4xx con campos de más en el error es una respuesta inválida", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_request", detail: "x" }, 400)]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it.each([204, 202, 302])("un %i inesperado es una respuesta inválida", async (status) => {
    const { client } = setup([new Response(null, { status })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 200 que no es JSON (el index.html de Vite) es una respuesta inválida", async () => {
    const { client } = setup([new Response("<!doctype html>", { status: 200, headers: { "Content-Type": "text/html" } })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("un 200 con JSON roto es una respuesta inválida", async () => {
    const { client } = setup([new Response("{", { status: 200, headers: { "Content-Type": "application/json" } })]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });
});

describe("fallos de red y de plazo", () => {
  it("un TypeError de fetch es un fallo de red", async () => {
    const { client } = setup([new TypeError("Failed to fetch")]);
    expect(await client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "network" });
  });

  it("un cuerpo cortado a mitad es un fallo de red", async () => {
    const { client } = setup([bodyThatIsCutOff]);
    expect(await client.getUnreadCount()).toEqual({ kind: "failed", reason: "network" });
  });

  it("un error que no es de red se propaga: es del código", async () => {
    const { client } = setup([new RangeError("bug")]);
    expect(await rejection(client.openConversation(ASSET_ID))).toBeInstanceOf(RangeError);
  });

  it("pasados 10 s sin respuesta es un fallo de plazo y limpia el temporizador", async () => {
    const { client, clock } = setup([neverResponds]);
    const pending = client.getUnreadCount();
    await tick();
    expect(clock.pending).toBe(1);
    clock.advance(TIMEOUT_MS);
    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
    expect(clock.pending).toBe(0);
  });

  it("el plazo también cubre un cuerpo que no llega", async () => {
    const { client, clock } = setup([
      (init) => {
        const body = new ReadableStream<Uint8Array>({
          start(controller) {
            init.signal.addEventListener("abort", () => controller.error(init.signal.reason), { once: true });
          },
        });
        return Promise.resolve(new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }));
      },
    ]);
    const pending = client.getUnreadCount();
    await tick();
    clock.advance(TIMEOUT_MS);
    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
  });

  it("abortar con la señal de quien pide sale como AbortError, sin clasificar", async () => {
    const { client, clock } = setup([neverResponds]);
    const controller = new AbortController();
    const pending = client.getUnreadCount(controller.signal);
    await tick();
    controller.abort();
    expect(((await rejection(pending)) as Error).name).toBe("AbortError");
    expect(clock.pending).toBe(0);
  });

  it("un fallo de red al enviar no reintenta: el mensaje pudo llegar y se reenvía con el mismo client_id", async () => {
    const { client, calls } = setup([new TypeError("Failed to fetch")]);
    expect(await client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "hola" })).toEqual({
      kind: "failed",
      reason: "network",
    });
    expect(calls).toHaveLength(1);
  });
});

describe("el reintento ante csrf_failed", () => {
  const csrfFailed = () => jsonResponse({ code: "csrf_failed" }, 403);

  it("pregunta quién soy, relee la cookie y reintenta una vez", async () => {
    let cookie = `csrftoken=${TOKEN_A}`;
    // Quién soy deja una cookie nueva: el cliente la relee en el segundo envío
    const t = setup([csrfFailed(), jsonResponse(conversation(), 201)], () => cookie, () => {
      cookie = `csrftoken=${TOKEN_B}`;
    });
    const outcome = await t.client.openConversation(ASSET_ID);
    expect(outcome.kind).toBe("created");
    expect(t.calls).toHaveLength(2);
    expect(t.refreshed).toBe(1);
    expect(t.calls[0]?.init.headers).toMatchObject({ "X-CSRFToken": TOKEN_A });
    expect(t.calls[1]?.init.headers).toMatchObject({ "X-CSRFToken": TOKEN_B });
  });

  it("si el segundo intento también falla por CSRF, lo dice y no reintenta más", async () => {
    const t = setup([csrfFailed()]);
    expect(await t.client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "hola" })).toEqual({
      kind: "failed",
      reason: "csrf",
    });
    expect(t.calls).toHaveLength(2);
    expect(t.refreshed).toBe(1);
  });

  it("el segundo intento puede dar otro resultado, que se clasifica como siempre", async () => {
    const t = setup([csrfFailed(), jsonResponse({ code: "not_found" }, 404)]);
    expect(await t.client.markConversationRead(CONVERSATION_ID, MESSAGE_ID)).toEqual({ kind: "notFound" });
    expect(t.calls).toHaveLength(2);
  });

  it("un 403 con otro código no reintenta", async () => {
    const t = setup([jsonResponse({ code: "permission_denied" }, 403)]);
    expect(await t.client.openConversation(ASSET_ID)).toEqual({ kind: "failed", reason: "request" });
    expect(t.calls).toHaveLength(1);
    expect(t.refreshed).toBe(0);
  });

  it("una lectura con un 403 no reintenta ni pregunta quién soy", async () => {
    const t = setup([csrfFailed()]);
    expect(await t.client.getUnreadCount()).toEqual({ kind: "failed", reason: "request" });
    expect(t.calls).toHaveLength(1);
    expect(t.refreshed).toBe(0);
  });

  it("un 401 no se reintenta", async () => {
    const t = setup([jsonResponse({ code: "not_authenticated" }, 401)]);
    expect(await t.client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "hola" })).toEqual({
      kind: "expired",
    });
    expect(t.calls).toHaveLength(1);
  });

  it("cada intento tiene su propio plazo", async () => {
    const t = setup([csrfFailed(), neverResponds]);
    const pending = t.client.openConversation(ASSET_ID);
    await tick();
    await tick();
    t.clock.advance(TIMEOUT_MS);
    expect(await pending).toEqual({ kind: "failed", reason: "timeout" });
  });
});

describe("enviar un mensaje", () => {
  it("201 es nuevo y 200 es el ya guardado con ese client_id", async () => {
    const body = message({ from_me: true });
    expect(await setup([jsonResponse(body, 201)]).client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "x" })).toEqual({
      kind: "created",
      message: body,
    });
    expect(await setup([jsonResponse(body, 200)]).client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "x" })).toEqual({
      kind: "duplicate",
      message: body,
    });
  });

  it("un mensaje con sender_id de más en la respuesta es una respuesta inválida", async () => {
    const { client } = setup([jsonResponse(message({ sender_id: 7 }), 201)]);
    expect(await client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "x" })).toEqual({
      kind: "failed",
      reason: "invalid",
    });
  });

  it.each([
    ["text_empty", { text: ["text_empty"] }],
    ["text_invisible", { text: ["text_invisible"] }],
    ["text_too_long", { text: ["text_too_long"] }],
    ["text_forbidden_character", { text: ["text_forbidden_character"] }],
    ["client_id_invalid", { client_id: ["client_id_invalid"] }],
    ["client_id_reused", { client_id: ["client_id_reused"] }],
  ])("400 con %s da el motivo", async (code, params) => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params }, 400)]);
    expect(await client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "x" })).toEqual({
      kind: "rejected",
      codes: [code],
    });
  });

  it("400 con varios campos junta los motivos", async () => {
    const { client } = setup([
      jsonResponse({ code: "invalid_fields", params: { text: ["text_empty"], client_id: ["client_id_invalid"] } }, 400),
    ]);
    expect(await client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "" })).toEqual({
      kind: "rejected",
      codes: ["text_empty", "client_id_invalid"],
    });
  });

  it("404, 413, 429 y 401 se clasifican", async () => {
    const send = (response: Response) =>
      setup([response]).client.sendMessage(CONVERSATION_ID, { clientId: CLIENT_ID, text: "x" });
    expect(await send(jsonResponse({ code: "not_found" }, 404))).toEqual({ kind: "notFound" });
    expect(await send(jsonResponse({ code: "payload_too_large" }, 413))).toEqual({ kind: "failed", reason: "tooLarge" });
    expect(await send(jsonResponse({ code: "throttled", retry_after: 42 }, 429))).toEqual({
      kind: "throttled",
      retryAfterSeconds: 42,
    });
    expect(await send(jsonResponse({ code: "not_authenticated" }, 401))).toEqual({ kind: "expired" });
  });
});

describe("marcar como leído", () => {
  it("200 devuelve el contador", async () => {
    const { client } = setup([jsonResponse({ unread_conversations: 4 })]);
    expect(await client.markConversationRead(CONVERSATION_ID, MESSAGE_ID)).toEqual({
      kind: "marked",
      unreadConversations: 4,
    });
  });

  it("un cuerpo inválido es una respuesta inválida", async () => {
    const { client } = setup([jsonResponse({ unread_conversations: -1 })]);
    expect(await client.markConversationRead(CONVERSATION_ID, MESSAGE_ID)).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("400 con message_invalid da el motivo", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_fields", params: { up_to: ["message_invalid"] } }, 400)]);
    expect(await client.markConversationRead(CONVERSATION_ID, MESSAGE_ID)).toEqual({
      kind: "rejected",
      codes: ["message_invalid"],
    });
  });
});

describe("las lecturas", () => {
  it("el contador devuelve el número validado", async () => {
    const { client } = setup([jsonResponse({ unread_conversations: 7 })]);
    expect(await client.getUnreadCount()).toEqual({ kind: "loaded", unreadConversations: 7 });
  });

  it("el contador con un campo de más es inválido", async () => {
    const { client } = setup([jsonResponse({ unread_conversations: 7, email: "a@b.es" })]);
    expect(await client.getUnreadCount()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("la bandeja devuelve la página validada", async () => {
    const page = { results: [listItem(), listItem({ unread_count: 3 })], next_cursor: CURSOR };
    const { client } = setup([jsonResponse(page)]);
    expect(await client.listConversations()).toEqual({ kind: "loaded", page });
  });

  it("la bandeja con un elemento inválido es inválida entera", async () => {
    const page = { results: [listItem(), listItem({ sender_id: 1 })], next_cursor: null };
    const { client } = setup([jsonResponse(page)]);
    expect(await client.listConversations()).toEqual({ kind: "failed", reason: "invalid" });
  });

  it("la bandeja con un cursor rechazado da el motivo", async () => {
    const { client } = setup([jsonResponse({ code: "invalid_parameters", params: { cursor: ["cursor_invalid"] } }, 400)]);
    expect(await client.listConversations({ cursor: "mal" })).toEqual({ kind: "rejected", codes: ["cursor_invalid"] });
  });

  it("la bandeja no tiene 404 en su contrato: es una petición rechazada", async () => {
    const { client } = setup([jsonResponse({ code: "not_found" }, 404)]);
    expect(await client.listConversations()).toEqual({ kind: "failed", reason: "request" });
  });

  it("la conversación devuelve el detalle validado y el 404 es no encontrada", async () => {
    const body = conversation({ role: "owner", asset: asset({ availability: "paused" }) });
    expect(await setup([jsonResponse(body)]).client.getConversation(CONVERSATION_ID)).toEqual({
      kind: "loaded",
      conversation: body,
    });
    expect(await setup([jsonResponse({ code: "not_found" }, 404)]).client.getConversation(CONVERSATION_ID)).toEqual({
      kind: "notFound",
    });
  });

  it("los mensajes devuelven la página validada y rechazan un limit malo con su motivo", async () => {
    const page = { results: [message(), message({ from_me: true })], has_more: true };
    expect(await setup([jsonResponse(page)]).client.listMessages(CONVERSATION_ID)).toEqual({ kind: "loaded", page });
    const rejected = setup([jsonResponse({ code: "invalid_parameters", params: { limit: ["limit_invalid"] } }, 400)]);
    expect(await rejected.client.listMessages(CONVERSATION_ID, { limit: 99 })).toEqual({
      kind: "rejected",
      codes: ["limit_invalid"],
    });
  });

  it("una lectura con 429 trae los segundos, y con 401 la sesión caducada", async () => {
    expect(await setup([jsonResponse({ code: "throttled", retry_after: 9 }, 429)]).client.getUnreadCount()).toEqual({
      kind: "throttled",
      retryAfterSeconds: 9,
    });
    expect(await setup([jsonResponse({ code: "not_authenticated" }, 401)]).client.getUnreadCount()).toEqual({
      kind: "expired",
    });
  });
});
