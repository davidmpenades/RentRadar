import { z } from "zod";

import type { PlaceFailure } from "../search/placeSearch";
import { hasJsonContentType } from "./http";
import { HttpStatusError, NetworkError, RequestTimeoutError, type FetchInit } from "./publicAssets";
import { runWithTimeout } from "./timeout";
import { InvalidResponseError } from "./validate";

type FetcherOptions<Handle> = {
  fetch: (input: string, init: FetchInit) => Promise<Response>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  timeoutMs: number;
};

const MUNICIPALITIES_URL = "/api/v1/public/municipalities/";
const REQUEST_TIMEOUT_MS = 10_000;
const MAX_SUGGESTIONS = 8;
const MAX_RETRY_AFTER_SECONDS = 86_400;

// Los máximos de texto son más holgados que los del servidor para no rechazar la lista si el backend sube un límite
export const suggestionSchema = z.strictObject({
  ine_code: z.string().min(1).max(16),
  name: z.string().min(1).max(200),
  province: z.string().min(1).max(100),
  latitude: z.number().min(-90).max(90),
  longitude: z.number().min(-180).max(180),
  area_hectares: z.number().positive(),
});

export const suggestionListSchema = z.strictObject({
  results: z.array(suggestionSchema).max(MAX_SUGGESTIONS),
  attribution: z.string().min(1).max(200),
});

export type SuggestionList = z.infer<typeof suggestionListSchema>;

const apiErrorSchema = z.strictObject({
  code: z.string(),
  params: z.record(z.string(), z.union([z.string(), z.array(z.string())])).optional(),
  retry_after: z.int().min(1).max(MAX_RETRY_AFTER_SECONDS),
});

export class ThrottledError extends Error {
  readonly retryAfterSeconds: number;

  constructor(retryAfterSeconds: number) {
    super("La API limitó las peticiones de sugerencias");
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

async function readJson(response: Response): Promise<unknown> {
  // Vite devuelve index.html con un 200 para las rutas que no conoce
  if (!hasJsonContentType(response)) {
    throw new InvalidResponseError();
  }
  try {
    return await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) throw new InvalidResponseError();
    throw error;
  }
}

// Solo el TypeError de fetch es un fallo de red; el de cualquier otra parte es un error del código
async function requestSuggestions(fetch: FetcherOptions<unknown>["fetch"], url: string, init: FetchInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (error) {
    if (error instanceof TypeError) throw new NetworkError();
    throw error;
  }
}

// Con 429 el cuerpo dice los segundos; cualquier otro estado no se lee
async function throttledError(response: Response): Promise<Error> {
  const parsed = apiErrorSchema.safeParse(await readJson(response));
  return parsed.success ? new ThrottledError(parsed.data.retry_after) : new InvalidResponseError();
}

export function createMunicipalitiesFetcher<Handle>(options: FetcherOptions<Handle>) {
  const { fetch, setTimer, clearTimer, timeoutMs } = options;

  return function fetchSuggestions(query: string, signal: AbortSignal): Promise<SuggestionList> {
    return runWithTimeout(
      { signal, timeoutMs, setTimer, clearTimer, onTimeout: () => new RequestTimeoutError() },
      async (inner) => {
        const url = `${MUNICIPALITIES_URL}?${new URLSearchParams({ q: query })}`;
        const response = await requestSuggestions(fetch, url, { credentials: "omit", signal: inner });
        if (response.status === 429) throw await throttledError(response);
        // El cuerpo de un error no se lee: nunca llega a la pantalla
        if (response.status !== 200) throw new HttpStatusError(response.status);
        const parsed = suggestionListSchema.safeParse(await readJson(response));
        if (!parsed.success) throw new InvalidResponseError();
        return parsed.data;
      },
    );
  };
}

export const fetchMunicipalitySuggestions = createMunicipalitiesFetcher({
  fetch: (input, init) => fetch(input, init),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
  timeoutMs: REQUEST_TIMEOUT_MS,
});

// Solo clasifica causas conocidas; un error inesperado se propaga para no esconder un fallo del código
export function classifySuggestionFailure(error: unknown): PlaceFailure {
  if (error instanceof ThrottledError) return { kind: "throttled", retryAfterSeconds: error.retryAfterSeconds };
  if (
    error instanceof HttpStatusError ||
    error instanceof NetworkError ||
    error instanceof RequestTimeoutError ||
    error instanceof InvalidResponseError
  ) {
    return { kind: "failed" };
  }
  throw error;
}
