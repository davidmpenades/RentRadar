import { z } from "zod";

import { hasJsonContentType } from "./http";
import { readCsrfToken, sessionClient } from "./session";
import { runWithTimeout } from "./timeout";

// Lo común a las escrituras de bienes y fotos: el token CSRF se lee de la cookie en cada envío,
// se reintenta una vez ante un CSRF vencido y el plazo cubre también la lectura del cuerpo

export type WriteFetchInit = {
  method: "POST" | "DELETE";
  credentials: "same-origin";
  signal: AbortSignal;
  headers: Record<string, string>;
  body?: BodyInit;
};

export type WriteRequest = {
  method: "POST" | "DELETE";
  url: string;
  // Un cuerpo JSON o un formulario; con un formulario el navegador pone el Content-Type con su separador
  json?: unknown;
  form?: FormData;
  timeoutMs: number;
};

// Los parámetros de un error de campo son listas; los de un identificador mal formado, un texto suelto
export const apiErrorSchema = z.strictObject({
  code: z.string(),
  params: z.record(z.string(), z.union([z.string(), z.array(z.string())])).optional(),
  retry_after: z.int().min(1).optional(),
});

export type ApiError = z.infer<typeof apiErrorSchema>;

export type ResponseReader = {
  readonly status: number;
  // undefined si el cuerpo no es JSON declarado o está roto; ningún esquema acepta undefined
  json(): Promise<unknown>;
  apiError(): Promise<ApiError | null>;
};

export type WriteFailure = { kind: "failed"; reason: "network" | "timeout" | "csrf" };

export type WriteClientOptions<Handle> = {
  fetch: (input: string, init: WriteFetchInit) => Promise<Response>;
  readCookies: () => string;
  // Quién soy deja una cookie CSRF nueva, que se relee al reintentar
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
};

// Los errores propios llevan solo la causa: ni el cuerpo ni lo que se escribió
class WriteTimeoutError extends Error {
  constructor() {
    super("La API tardó demasiado en responder");
  }
}

class WriteNetworkError extends Error {
  constructor() {
    super("No se pudo conectar con la API");
  }
}

const CSRF_EXPIRED = Symbol("csrf expired");

// Solo el vencimiento y la red son fallos conocidos; cualquier otro error es del código y se propaga
function failureReason(error: unknown): "timeout" | "network" {
  if (error instanceof WriteTimeoutError) return "timeout";
  if (error instanceof WriteNetworkError) return "network";
  throw error;
}

function createReader(response: Response): ResponseReader {
  let json: Promise<unknown> | null = null;
  let apiError: Promise<ApiError | null> | null = null;

  async function readJson(): Promise<unknown> {
    // Vite devuelve index.html con un 200 para las rutas que no conoce
    if (!hasJsonContentType(response)) return undefined;
    try {
      return await response.json();
    } catch (error) {
      if (error instanceof SyntaxError) return undefined;
      // Un TypeError del flujo es una conexión cortada a mitad del cuerpo
      if (error instanceof TypeError) throw new WriteNetworkError();
      throw error;
    }
  }

  const reader: ResponseReader = {
    status: response.status,
    json: () => (json ??= readJson()),
    apiError: () =>
      (apiError ??= reader.json().then((body) => {
        const parsed = apiErrorSchema.safeParse(body);
        return parsed.success ? parsed.data : null;
      })),
  };
  return reader;
}

export function createWriteClient<Handle>(options: WriteClientOptions<Handle>) {
  const { fetch, readCookies, refreshSession, setTimer, clearTimer } = options;

  // Solo el TypeError de fetch es un fallo de red; el de cualquier otra parte es un error del código
  async function send(request: WriteRequest, signal: AbortSignal): Promise<Response> {
    const token = readCsrfToken(readCookies());
    const init: WriteFetchInit = {
      method: request.method,
      credentials: "same-origin",
      signal,
      headers: {
        ...(request.json !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { "X-CSRFToken": token } : {}),
      },
      ...(request.json !== undefined ? { body: JSON.stringify(request.json) } : {}),
      ...(request.form !== undefined ? { body: request.form } : {}),
    };
    try {
      return await fetch(request.url, init);
    } catch (error) {
      if (error instanceof TypeError) throw new WriteNetworkError();
      throw error;
    }
  }

  function attempt<T>(
    request: WriteRequest,
    interpret: (reader: ResponseReader) => Promise<T> | T,
    signal?: AbortSignal,
  ): Promise<T | typeof CSRF_EXPIRED> {
    return runWithTimeout(
      { signal, timeoutMs: request.timeoutMs, setTimer, clearTimer, onTimeout: () => new WriteTimeoutError() },
      async (inner) => {
        const reader = createReader(await send(request, inner));
        // Solo un 403 con ese código es un CSRF vencido: cualquier otro 403 lo interpreta quien llama
        if (reader.status === 403 && (await reader.apiError())?.code === "csrf_failed") return CSRF_EXPIRED;
        return interpret(reader);
      },
    );
  }

  async function execute<T>(
    request: WriteRequest,
    interpret: (reader: ResponseReader) => Promise<T> | T,
    signal?: AbortSignal,
  ): Promise<T | WriteFailure> {
    try {
      let result = await attempt(request, interpret, signal);
      if (result === CSRF_EXPIRED) {
        await refreshSession();
        result = await attempt(request, interpret, signal);
      }
      return result === CSRF_EXPIRED ? { kind: "failed", reason: "csrf" } : result;
    } catch (error) {
      // Un AbortError de quien pidió y cualquier error del código salen tal cual
      return { kind: "failed", reason: failureReason(error) };
    }
  }

  return { execute };
}

export const writeClient = createWriteClient({
  fetch: (input, init) => fetch(input, init),
  readCookies: () => document.cookie,
  refreshSession: () => sessionClient.whoAmI(),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
});
