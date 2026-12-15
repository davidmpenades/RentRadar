import { z } from "zod";

import { hasJsonContentType } from "./http";
import type { components } from "./schema.gen";
import { readCsrfToken, sessionClient, type SessionFetchInit } from "./session";
import { runWithTimeout } from "./timeout";
import { publicAssetSchema } from "./validate";

type ConversationContract = components["schemas"]["Conversation"];
type ConversationPageContract = components["schemas"]["ConversationPage"];
type MessageContract = components["schemas"]["Message"];
type MessagePageContract = components["schemas"]["MessagePage"];
type UnreadCountContract = components["schemas"]["UnreadCount"];

const CONVERSATIONS_URL = "/api/v1/conversations/";
const UNREAD_URL = "/api/v1/me/unread-conversations/";
const REQUEST_TIMEOUT_MS = 10_000;
const MAX_RETRY_AFTER_SECONDS = 86_400;

export const MAX_INBOX_PAGE = 30;
export const MAX_MESSAGE_PAGE = 50;
const MAX_TEXT_CODE_POINTS = 2000;
const MAX_PREVIEW_CODE_POINTS = 120;
const DISPLAY_NAME_MAX_CODE_POINTS = 30;
// Una cota barata antes de contar puntos de código: 2000 puntos caben en 4000 unidades UTF-16
const MAX_TEXT_UNITS = 4 * MAX_TEXT_CODE_POINTS;
const INBOX_CURSOR = /^\d{1,17}\.[0-9a-f-]{36}$/;

// El servidor siempre emite el UUID en minúsculas: otra forma no llegaría a una ruta válida
export const publicIdSchema = z.uuidv4().refine((value) => value === value.toLowerCase());

const isoDateTime = z.iso.datetime({ offset: true });

function codePointsBetween(min: number, max: number) {
  return (value: string) => {
    const count = [...value].length;
    return count >= min && count <= max;
  };
}

function hasUniqueIds(items: { id: string }[]): boolean {
  return new Set(items.map((item) => item.id)).size === items.length;
}

const { title, category_slug } = publicAssetSchema.shape;

// Sin enum de disponibilidad por rol aquí: la pareja se comprueba en la conversación
const conversationAssetSchema = z.strictObject({
  id: publicIdSchema,
  title,
  category_slug,
  photo_id: publicIdSchema.nullable(),
  availability: z.enum(["available", "unavailable", "active", "paused"]),
});

const ROLE_AVAILABILITY = {
  interested: ["available", "unavailable"],
  owner: ["active", "paused"],
} as const;

type ConversationShape = {
  role: "interested" | "owner";
  other_display_name: string | null;
  other_party_deleted: boolean;
  asset: { availability: string } | null;
};

// La otra parte eliminada no tiene alias, y el bien solo falta si lo tenía ella: la superviviente es entonces la interesada
function isCoherent(item: ConversationShape): boolean {
  if (item.other_party_deleted && item.other_display_name !== null) return false;
  if (item.asset === null) return item.other_party_deleted && item.role === "interested";
  return (ROLE_AVAILABILITY[item.role] as readonly string[]).includes(item.asset.availability);
}

const roleSchema = z.enum(["interested", "owner"]);

// Nulo hasta que la otra parte escribe o si no tiene alias; nunca una cadena vacía
const otherDisplayNameSchema = z.string().max(DISPLAY_NAME_MAX_CODE_POINTS * 4).refine(codePointsBetween(2, DISPLAY_NAME_MAX_CODE_POINTS)).nullable();

export const conversationSchema = z
  .strictObject({
    id: publicIdSchema,
    role: roleSchema,
    other_display_name: otherDisplayNameSchema,
    other_party_deleted: z.boolean(),
    asset: conversationAssetSchema.nullable(),
  })
  .refine(isCoherent);

export const lastMessageSchema = z.strictObject({
  preview: z.string().max(MAX_PREVIEW_CODE_POINTS * 4).refine(codePointsBetween(1, MAX_PREVIEW_CODE_POINTS)),
  created_at: isoDateTime,
  from_me: z.boolean(),
});

export const conversationListItemSchema = z
  .strictObject({
    id: publicIdSchema,
    role: roleSchema,
    other_display_name: otherDisplayNameSchema,
    other_party_deleted: z.boolean(),
    asset: conversationAssetSchema.nullable(),
    activity_at: isoDateTime,
    unread_count: z.int().min(0),
    last_message: lastMessageSchema,
  })
  .refine(isCoherent);

export const conversationPageSchema = z.strictObject({
  results: z.array(conversationListItemSchema).max(MAX_INBOX_PAGE).refine(hasUniqueIds),
  next_cursor: z.string().max(60).regex(INBOX_CURSOR).nullable(),
});

export const messageSchema = z.strictObject({
  id: publicIdSchema,
  text: z.string().max(MAX_TEXT_UNITS).refine(codePointsBetween(1, MAX_TEXT_CODE_POINTS)),
  created_at: isoDateTime,
  from_me: z.boolean(),
});

export const messagePageSchema = z.strictObject({
  results: z.array(messageSchema).max(MAX_MESSAGE_PAGE).refine(hasUniqueIds),
  has_more: z.boolean(),
});

export const unreadCountSchema = z.strictObject({ unread_conversations: z.int().min(0) });

export type Conversation = z.infer<typeof conversationSchema>;
export type ConversationListItem = z.infer<typeof conversationListItemSchema>;
export type ConversationPage = z.infer<typeof conversationPageSchema>;
export type Message = z.infer<typeof messageSchema>;
export type MessagePage = z.infer<typeof messagePageSchema>;

// Cada función comprueba en compilación que el esquema cabe en el tipo generado
function parseConversation(json: unknown): Conversation | null {
  const parsed = conversationSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies ConversationContract) : null;
}

function parseConversationPage(json: unknown): ConversationPage | null {
  const parsed = conversationPageSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies ConversationPageContract) : null;
}

function parseMessage(json: unknown): Message | null {
  const parsed = messageSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies MessageContract) : null;
}

function parseMessagePage(json: unknown): MessagePage | null {
  const parsed = messagePageSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies MessagePageContract) : null;
}

function parseUnreadCount(json: unknown): number | null {
  const parsed = unreadCountSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies UnreadCountContract).unread_conversations : null;
}

const apiErrorSchema = z.strictObject({
  code: z.string(),
  params: z.record(z.string(), z.array(z.string())).optional(),
  retry_after: z.int().min(1).optional(),
});

export const REJECTION_CODES = [
  "asset_id_invalid",
  "asset_is_own",
  "text_empty",
  "text_invisible",
  "text_too_long",
  "text_forbidden_character",
  "client_id_invalid",
  "client_id_reused",
  "message_invalid",
  "cursor_invalid",
  "limit_invalid",
] as const;

// "unknown" conserva el rechazo cuando el servidor manda un motivo que este cliente aún no conoce
export type RejectionCode = (typeof REJECTION_CODES)[number] | "unknown";

export type FailureReason = "csrf" | "request" | "network" | "server" | "invalid" | "timeout" | "tooLarge";

type Failed = { kind: "failed"; reason: FailureReason };
type Problem =
  | { kind: "notFound" }
  | { kind: "expired" }
  | { kind: "throttled"; retryAfterSeconds: number }
  | { kind: "rejected"; codes: RejectionCode[] }
  | Failed;

export type OpenOutcome =
  | { kind: "created"; conversation: Conversation }
  | { kind: "reopened"; conversation: Conversation }
  | Problem;
export type ListConversationsOutcome = { kind: "loaded"; page: ConversationPage } | Problem;
export type GetConversationOutcome = { kind: "loaded"; conversation: Conversation } | Problem;
export type ListMessagesOutcome = { kind: "loaded"; page: MessagePage } | Problem;
export type SendOutcome =
  | { kind: "created"; message: Message }
  | { kind: "duplicate"; message: Message }
  | Problem;
export type ReadOutcome = { kind: "marked"; unreadConversations: number } | Problem;
export type UnreadOutcome = { kind: "loaded"; unreadConversations: number } | Problem;

type Outcome<Ok extends { kind: string }> = Ok | Problem;
type Attempt<Ok extends { kind: string }> = Outcome<Ok> | { kind: "csrf" };

// Los errores propios llevan solo la causa: ni el cuerpo ni la dirección pedida
class MessagingTimeoutError extends Error {
  constructor() {
    super("La API tardó demasiado en responder");
  }
}

class MessagingNetworkError extends Error {
  constructor() {
    super("No se pudo conectar con la API");
  }
}

type RequestSpec<Ok extends { kind: string }> = {
  method: "GET" | "POST";
  url: string;
  body?: Record<string, string>;
  // Cada estado de éxito valida su cuerpo; null es una respuesta inválida
  success: Partial<Record<number, (json: unknown) => Ok | null>>;
  // Solo las operaciones cuyo contrato incluye el 404 o el 400 por motivo los clasifican
  notFound?: boolean;
  rejects?: boolean;
};

type ClientOptions<Handle> = {
  fetch: (input: string, init: SessionFetchInit) => Promise<Response>;
  readCookies: () => string;
  // Quién soy deja una cookie CSRF nueva, que se relee al reintentar
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  timeoutMs: number;
};

export type MessagingClient = ReturnType<typeof createMessagingClient>;

const isServerError = (status: number) => status >= 500 && status < 600;
const isClientError = (status: number) => status >= 400 && status < 500;

// Devuelve undefined si el cuerpo no es JSON: ningún esquema acepta undefined
async function readJson(response: Response): Promise<unknown> {
  // Vite devuelve index.html con un 200 para las rutas que no conoce
  if (!hasJsonContentType(response)) return undefined;
  try {
    return await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) return undefined;
    // Un TypeError del flujo es una conexión cortada a mitad del cuerpo
    if (error instanceof TypeError) throw new MessagingNetworkError();
    throw error;
  }
}

async function readApiError(response: Response) {
  const parsed = apiErrorSchema.safeParse(await readJson(response));
  return parsed.success ? parsed.data : null;
}

function rejectionCodes(params: Record<string, string[]> | undefined): RejectionCode[] {
  const codes = Object.values(params ?? {}).flat();
  return codes.map((code) => REJECTION_CODES.find((known) => known === code) ?? "unknown");
}

function isCsrf(attempt: { kind: string }): attempt is { kind: "csrf" } {
  return attempt.kind === "csrf";
}

function failed(reason: FailureReason): Failed {
  return { kind: "failed", reason };
}

async function interpret<Ok extends { kind: string }>(spec: RequestSpec<Ok>, response: Response): Promise<Attempt<Ok>> {
  const { status } = response;
  // El cuerpo de un 401, un 404, un 413 o un fallo del servidor no se lee: nunca llega a la pantalla
  if (status === 401) return { kind: "expired" };
  if (isServerError(status)) return failed("server");
  const accept = spec.success[status];
  if (accept) return accept(await readJson(response)) ?? failed("invalid");
  if (status === 413) return failed("tooLarge");
  if (status === 404 && spec.notFound) return { kind: "notFound" };
  if (!isClientError(status)) return failed("invalid");

  const error = await readApiError(response);
  if (!error) return failed("invalid");
  if (status === 403 && error.code === "csrf_failed") return { kind: "csrf" };
  if (status === 429) {
    // Cuenta el cuerpo; la cabecera Retry-After se ignora
    const seconds = error.retry_after;
    if (error.code !== "throttled" || seconds === undefined || seconds > MAX_RETRY_AFTER_SECONDS) return failed("invalid");
    return { kind: "throttled", retryAfterSeconds: seconds };
  }
  if (status === 400 && spec.rejects && (error.code === "invalid_fields" || error.code === "invalid_parameters")) {
    const codes = rejectionCodes(error.params);
    return codes.length > 0 ? { kind: "rejected", codes } : failed("invalid");
  }
  return failed("request");
}

// Solo el vencimiento y la red son fallos conocidos; cualquier otro error es del código y se propaga
function failureReason(error: unknown): "timeout" | "network" {
  if (error instanceof MessagingTimeoutError) return "timeout";
  if (error instanceof MessagingNetworkError) return "network";
  throw error;
}

export function createMessagingClient<Handle>(options: ClientOptions<Handle>) {
  const { fetch, readCookies, refreshSession, setTimer, clearTimer, timeoutMs } = options;

  // Solo el TypeError de fetch es un fallo de red; el de cualquier otra parte es un error del código
  async function send(url: string, init: SessionFetchInit): Promise<Response> {
    try {
      return await fetch(url, init);
    } catch (error) {
      if (error instanceof TypeError) throw new MessagingNetworkError();
      throw error;
    }
  }

  // El token se lee de la cookie en cada envío y solo viaja si tiene la forma correcta
  function postHeaders(): Record<string, string> {
    const token = readCsrfToken(readCookies());
    return { "Content-Type": "application/json", ...(token ? { "X-CSRFToken": token } : {}) };
  }

  async function attempt<Ok extends { kind: string }>(spec: RequestSpec<Ok>, signal?: AbortSignal): Promise<Attempt<Ok>> {
    try {
      return await runWithTimeout(
        { signal, timeoutMs, setTimer, clearTimer, onTimeout: () => new MessagingTimeoutError() },
        async (inner) =>
          interpret(
            spec,
            await send(spec.url, {
              method: spec.method,
              credentials: "same-origin",
              signal: inner,
              ...(spec.method === "POST" ? { headers: postHeaders() } : {}),
              ...(spec.body !== undefined ? { body: JSON.stringify(spec.body) } : {}),
            }),
          ),
      );
    } catch (error) {
      // Un AbortError de quien pidió y cualquier error del código salen tal cual
      return failed(failureReason(error));
    }
  }

  // Una escritura con un CSRF vencido se reintenta una vez; una lectura no lleva CSRF y no se reintenta
  async function execute<Ok extends { kind: string }>(spec: RequestSpec<Ok>, signal?: AbortSignal): Promise<Outcome<Ok>> {
    let result = await attempt(spec, signal);
    if (isCsrf(result) && spec.method === "POST") {
      await refreshSession();
      result = await attempt(spec, signal);
    }
    if (!isCsrf(result)) return result;
    return failed(spec.method === "POST" ? "csrf" : "request");
  }

  const conversationUrl = (id: string) => `${CONVERSATIONS_URL}${encodeURIComponent(id)}/`;

  function openConversation(assetId: string, signal?: AbortSignal): Promise<OpenOutcome> {
    return execute<OpenOutcome>(
      {
        method: "POST",
        url: CONVERSATIONS_URL,
        body: { asset_id: assetId },
        success: {
          201: (json) => {
            const conversation = parseConversation(json);
            return conversation && { kind: "created", conversation };
          },
          200: (json) => {
            const conversation = parseConversation(json);
            return conversation && { kind: "reopened", conversation };
          },
        },
        rejects: true,
        notFound: true,
      },
      signal,
    );
  }

  function listConversations(
    params: { cursor?: string } = {},
    signal?: AbortSignal,
  ): Promise<ListConversationsOutcome> {
    const query = new URLSearchParams();
    if (params.cursor !== undefined) query.set("cursor", params.cursor);
    const suffix = query.size > 0 ? `?${query}` : "";
    return execute<ListConversationsOutcome>(
      {
        method: "GET",
        url: `${CONVERSATIONS_URL}${suffix}`,
        success: {
          200: (json) => {
            const page = parseConversationPage(json);
            return page && { kind: "loaded", page };
          },
        },
        rejects: true,
      },
      signal,
    );
  }

  function getConversation(id: string, signal?: AbortSignal): Promise<GetConversationOutcome> {
    return execute<GetConversationOutcome>(
      {
        method: "GET",
        url: conversationUrl(id),
        success: {
          200: (json) => {
            const conversation = parseConversation(json);
            return conversation && { kind: "loaded", conversation };
          },
        },
        notFound: true,
      },
      signal,
    );
  }

  function listMessages(
    id: string,
    params: { before?: string; limit?: number } = {},
    signal?: AbortSignal,
  ): Promise<ListMessagesOutcome> {
    const query = new URLSearchParams();
    if (params.before !== undefined) query.set("before", params.before);
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    const suffix = query.size > 0 ? `?${query}` : "";
    return execute<ListMessagesOutcome>(
      {
        method: "GET",
        url: `${conversationUrl(id)}messages/${suffix}`,
        success: {
          200: (json) => {
            const page = parseMessagePage(json);
            return page && { kind: "loaded", page };
          },
        },
        notFound: true,
        rejects: true,
      },
      signal,
    );
  }

  function sendMessage(
    id: string,
    message: { clientId: string; text: string },
    signal?: AbortSignal,
  ): Promise<SendOutcome> {
    return execute<SendOutcome>(
      {
        method: "POST",
        url: `${conversationUrl(id)}messages/`,
        body: { client_id: message.clientId, text: message.text },
        success: {
          201: (json) => {
            const parsed = parseMessage(json);
            return parsed && { kind: "created", message: parsed };
          },
          200: (json) => {
            const parsed = parseMessage(json);
            return parsed && { kind: "duplicate", message: parsed };
          },
        },
        notFound: true,
        rejects: true,
      },
      signal,
    );
  }

  function markConversationRead(id: string, upTo: string, signal?: AbortSignal): Promise<ReadOutcome> {
    return execute<ReadOutcome>(
      {
        method: "POST",
        url: `${conversationUrl(id)}read/`,
        body: { up_to: upTo },
        success: {
          200: (json) => {
            const count = parseUnreadCount(json);
            return count === null ? null : { kind: "marked", unreadConversations: count };
          },
        },
        notFound: true,
        rejects: true,
      },
      signal,
    );
  }

  function getUnreadCount(signal?: AbortSignal): Promise<UnreadOutcome> {
    return execute<UnreadOutcome>(
      {
        method: "GET",
        url: UNREAD_URL,
        success: {
          200: (json) => {
            const count = parseUnreadCount(json);
            return count === null ? null : { kind: "loaded", unreadConversations: count };
          },
        },
      },
      signal,
    );
  }

  return {
    openConversation,
    listConversations,
    getConversation,
    listMessages,
    sendMessage,
    markConversationRead,
    getUnreadCount,
  };
}

export const messagingClient = createMessagingClient({
  fetch: (input, init) => fetch(input, init),
  readCookies: () => document.cookie,
  refreshSession: () => sessionClient.whoAmI(),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
  timeoutMs: REQUEST_TIMEOUT_MS,
});
