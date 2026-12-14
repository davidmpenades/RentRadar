import { z } from "zod";

import { hasJsonContentType } from "./http";
import type { components } from "./schema.gen";
import { readCsrfToken, sessionClient } from "./session";
import { runWithTimeout } from "./timeout";

type ProfileContract = components["schemas"]["Profile"];

const PROFILE_URL = "/api/v1/me/profile/";
const SKIP_URL = "/api/v1/me/profile/skip/";
const REQUEST_TIMEOUT_MS = 10_000;
const MAX_RETRY_AFTER_SECONDS = 86_400;
export const DISPLAY_NAME_MIN_CODE_POINTS = 2;
export const DISPLAY_NAME_MAX_CODE_POINTS = 30;

function isEmptyOrWithinLimits(value: string): boolean {
  const count = [...value].length;
  return count === 0 || (count >= DISPLAY_NAME_MIN_CODE_POINTS && count <= DISPLAY_NAME_MAX_CODE_POINTS);
}

// Una cota barata antes de contar puntos de código: 30 caben en 120 unidades UTF-16
export const profileSchema = z.strictObject({
  display_name: z
    .string()
    .max(DISPLAY_NAME_MAX_CODE_POINTS * 4)
    .refine(isEmptyOrWithinLimits),
});

export type Profile = z.infer<typeof profileSchema>;

function parseProfile(json: unknown): string | null {
  const parsed = profileSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies ProfileContract).display_name : null;
}

const apiErrorSchema = z.strictObject({
  code: z.string(),
  params: z.record(z.string(), z.array(z.string())).optional(),
  retry_after: z.int().min(1).optional(),
});

const REJECTION_CODES = ["has_at_sign", "too_short", "too_long", "character_not_allowed", "needs_letter", "reserved"] as const;

// "unknown" conserva el rechazo cuando el servidor manda un motivo que este cliente aún no conoce
export type DisplayNameRejection = (typeof REJECTION_CODES)[number] | "unknown";

export type FailureReason = "csrf" | "request" | "network" | "server" | "invalid" | "timeout" | "tooLarge";

type Failed = { kind: "failed"; reason: FailureReason };
type Expired = { kind: "expired" };

export type GetProfileOutcome = { kind: "loaded"; displayName: string } | Expired | Failed;
export type SaveDisplayNameOutcome =
  | { kind: "saved"; displayName: string }
  | { kind: "rejected"; code: DisplayNameRejection }
  | { kind: "throttled"; retryAfterSeconds: number }
  | Expired
  | Failed;
export type SkipOutcome = { kind: "skipped" } | Expired | Failed;

// Los resultados públicos son subconjuntos de este: cada operación solo puede dar algunos
type Outcome<Ok extends { kind: string }> =
  | Ok
  | Expired
  | Failed
  | { kind: "rejected"; code: DisplayNameRejection }
  | { kind: "throttled"; retryAfterSeconds: number };
type Attempt<Ok extends { kind: string }> = Outcome<Ok> | { kind: "csrf" };

// Los errores propios llevan solo la causa: ni el cuerpo ni lo que se escribió
class ProfileTimeoutError extends Error {
  constructor() {
    super("La API tardó demasiado en responder");
  }
}

class ProfileNetworkError extends Error {
  constructor() {
    super("No se pudo conectar con la API");
  }
}

export type ProfileFetchInit = {
  method: "GET" | "PUT" | "POST";
  credentials: "same-origin";
  signal: AbortSignal;
  headers?: Record<string, string>;
  body?: string;
};

type RequestSpec<Ok extends { kind: string }> = {
  method: "GET" | "PUT" | "POST";
  url: string;
  body?: Record<string, string>;
  // Qué estado de éxito acepta y cómo valida su cuerpo; null es una respuesta inválida
  successStatus: number;
  success: (json: unknown) => Ok | null;
  // Solo la escritura del alias tiene motivos de rechazo y un límite de cambios; las demás no
  rejects?: boolean;
  throttles?: boolean;
};

type ClientOptions<Handle> = {
  fetch: (input: string, init: ProfileFetchInit) => Promise<Response>;
  readCookies: () => string;
  // Quién soy deja una cookie CSRF nueva, que se relee al reintentar
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  timeoutMs: number;
};

export type ProfileClient = ReturnType<typeof createProfileClient>;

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
    if (error instanceof TypeError) throw new ProfileNetworkError();
    throw error;
  }
}

async function readApiError(response: Response) {
  const parsed = apiErrorSchema.safeParse(await readJson(response));
  return parsed.success ? parsed.data : null;
}

function rejectionOf(params: Record<string, string[]> | undefined): DisplayNameRejection {
  const code = params?.display_name?.[0]?.replace(/^display_name_/, "");
  return REJECTION_CODES.find((known) => known === code) ?? "unknown";
}

function isCsrf(attempt: { kind: string }): attempt is { kind: "csrf" } {
  return attempt.kind === "csrf";
}

function failed(reason: FailureReason): Failed {
  return { kind: "failed", reason };
}

async function interpret<Ok extends { kind: string }>(spec: RequestSpec<Ok>, response: Response): Promise<Attempt<Ok>> {
  const { status } = response;
  // El cuerpo de un 401, un 413 o un fallo del servidor no se lee: nunca llega a la pantalla
  if (status === 401) return { kind: "expired" };
  if (isServerError(status)) return failed("server");
  if (status === spec.successStatus) return spec.success(await readJson(response)) ?? failed("invalid");
  if (status === 413) return failed("tooLarge");
  if (!isClientError(status)) return failed("invalid");

  const error = await readApiError(response);
  if (!error) return failed("invalid");
  if (status === 403 && error.code === "csrf_failed") return { kind: "csrf" };
  if (status === 429 && spec.throttles) {
    // Cuenta el cuerpo; la cabecera Retry-After se ignora
    const seconds = error.retry_after;
    if (error.code !== "throttled" || seconds === undefined || seconds > MAX_RETRY_AFTER_SECONDS) return failed("invalid");
    return { kind: "throttled", retryAfterSeconds: seconds };
  }
  if (status === 400 && spec.rejects && error.code === "invalid_fields") {
    return { kind: "rejected", code: rejectionOf(error.params) };
  }
  return failed("request");
}

// Solo el vencimiento y la red son fallos conocidos; cualquier otro error es del código y se propaga
function failureReason(error: unknown): "timeout" | "network" {
  if (error instanceof ProfileTimeoutError) return "timeout";
  if (error instanceof ProfileNetworkError) return "network";
  throw error;
}

export function createProfileClient<Handle>(options: ClientOptions<Handle>) {
  const { fetch, readCookies, refreshSession, setTimer, clearTimer, timeoutMs } = options;

  // Solo el TypeError de fetch es un fallo de red; el de cualquier otra parte es un error del código
  async function send(url: string, init: ProfileFetchInit): Promise<Response> {
    try {
      return await fetch(url, init);
    } catch (error) {
      if (error instanceof TypeError) throw new ProfileNetworkError();
      throw error;
    }
  }

  // El token se lee de la cookie en cada envío y solo viaja si tiene la forma correcta
  function writeHeaders(): Record<string, string> {
    const token = readCsrfToken(readCookies());
    return { "Content-Type": "application/json", ...(token ? { "X-CSRFToken": token } : {}) };
  }

  async function attempt<Ok extends { kind: string }>(spec: RequestSpec<Ok>, signal?: AbortSignal): Promise<Attempt<Ok>> {
    try {
      return await runWithTimeout(
        { signal, timeoutMs, setTimer, clearTimer, onTimeout: () => new ProfileTimeoutError() },
        async (inner) =>
          interpret(
            spec,
            await send(spec.url, {
              method: spec.method,
              credentials: "same-origin",
              signal: inner,
              ...(spec.method !== "GET" ? { headers: writeHeaders() } : {}),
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
    if (isCsrf(result) && spec.method !== "GET") {
      await refreshSession();
      result = await attempt(spec, signal);
    }
    if (!isCsrf(result)) return result;
    return failed(spec.method === "GET" ? "request" : "csrf");
  }

  function getProfile(signal?: AbortSignal): Promise<GetProfileOutcome> {
    return execute<{ kind: "loaded"; displayName: string }>(
      {
        method: "GET",
        url: PROFILE_URL,
        successStatus: 200,
        success: (json) => {
          const displayName = parseProfile(json);
          return displayName === null ? null : { kind: "loaded", displayName };
        },
      },
      signal,
    ) as Promise<GetProfileOutcome>;
  }

  function saveDisplayName(displayName: string, signal?: AbortSignal): Promise<SaveDisplayNameOutcome> {
    return execute<{ kind: "saved"; displayName: string }>(
      {
        method: "PUT",
        url: PROFILE_URL,
        body: { display_name: displayName },
        successStatus: 200,
        success: (json) => {
          const saved = parseProfile(json);
          return saved === null ? null : { kind: "saved", displayName: saved };
        },
        rejects: true,
        throttles: true,
      },
      signal,
    ) as Promise<SaveDisplayNameOutcome>;
  }

  function skipDisplayNameProposal(signal?: AbortSignal): Promise<SkipOutcome> {
    return execute<{ kind: "skipped" }>(
      { method: "POST", url: SKIP_URL, successStatus: 204, success: () => ({ kind: "skipped" }) },
      signal,
    ) as Promise<SkipOutcome>;
  }

  return { getProfile, saveDisplayName, skipDisplayNameProposal };
}

export const profileClient = createProfileClient({
  fetch: (input, init) => fetch(input, init),
  readCookies: () => document.cookie,
  refreshSession: () => sessionClient.whoAmI(),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
  timeoutMs: REQUEST_TIMEOUT_MS,
});
