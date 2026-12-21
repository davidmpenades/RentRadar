import { z } from "zod";

import { MAX_PHOTOS, photoSchema } from "./assetDetail";
import { hasJsonContentType } from "./http";
import type { FailureKind } from "./publicAssets";
import type { components } from "./schema.gen";
import { runWithTimeout } from "./timeout";
import { MAX_ASSETS, publicAssetSchema } from "./validate";

type OwnAssetListContract = components["schemas"]["OwnAssetList"];

// Las cookies del mismo origen llevan la sesión; no hay cuerpo ni cabeceras
export type OwnAssetsFetchInit = { credentials: "same-origin"; signal: AbortSignal };

type FetcherOptions<Handle> = {
  fetch: (input: string, init: OwnAssetsFetchInit) => Promise<Response>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  timeoutMs: number;
};

// Con el estado ya acotado a los dos valores que el cliente admite
export type OwnAsset = z.infer<typeof ownAssetSchema>;
export type OwnAssetList = z.infer<typeof ownAssetListSchema>;

export type OwnAssetsOutcome =
  | { kind: "loaded"; list: OwnAssetList }
  | { kind: "expired" }
  | { kind: "failed"; reason: FailureKind };

const OWN_ASSETS_URL = "/api/v1/me/assets/";
const REQUEST_TIMEOUT_MS = 10_000;

const { public_id, title, category_slug, category_name, price, currency, price_unit } = publicAssetSchema.shape;

// Los siete campos comunes se validan igual que en la lista pública; el estado solo admite los dos valores del bien.
// Las fotos van en orden de subida y la marca solo es cierta en un bien en pausa cuyo punto es el centro del municipio
export const ownAssetSchema = z.strictObject({
  public_id,
  title,
  category_slug,
  category_name,
  price,
  currency,
  price_unit,
  status: z.enum(["active", "paused"]),
  photos: z
    .array(photoSchema)
    .max(MAX_PHOTOS)
    .refine((photos) => new Set(photos.map((photo) => photo.public_id)).size === photos.length),
  location_is_municipality_center: z.boolean(),
});

export const ownAssetListSchema = z.strictObject({
  results: z
    .array(ownAssetSchema)
    .max(MAX_ASSETS)
    .refine((assets) => new Set(assets.map((asset) => asset.public_id)).size === assets.length),
  incomplete: z.boolean(),
});

// Comprueba en compilación que el esquema cabe en el tipo generado
function parseOwnAssetList(json: unknown): OwnAssetList | null {
  const parsed = ownAssetListSchema.safeParse(json);
  return parsed.success ? (parsed.data satisfies OwnAssetListContract) : null;
}

// Los errores propios llevan solo la causa: ni el cuerpo ni la dirección pedida
class OwnAssetsTimeoutError extends Error {
  constructor() {
    super("La API tardó demasiado en responder");
  }
}

class OwnAssetsNetworkError extends Error {
  constructor() {
    super("No se pudo conectar con la API");
  }
}

// Solo el TypeError de fetch es un fallo de red; el de cualquier otra parte es un error del código
async function send(fetch: FetcherOptions<unknown>["fetch"], init: OwnAssetsFetchInit): Promise<Response> {
  try {
    return await fetch(OWN_ASSETS_URL, init);
  } catch (error) {
    if (error instanceof TypeError) throw new OwnAssetsNetworkError();
    throw error;
  }
}

// Devuelve undefined si el cuerpo no es JSON: ningún esquema acepta undefined
async function readJson(response: Response): Promise<unknown> {
  // Vite devuelve index.html con un 200 para las rutas que no conoce
  if (!hasJsonContentType(response)) return undefined;
  try {
    return await response.json();
  } catch (error) {
    if (error instanceof SyntaxError) return undefined;
    // Un TypeError del flujo es una conexión cortada a mitad del cuerpo
    if (error instanceof TypeError) throw new OwnAssetsNetworkError();
    throw error;
  }
}

async function interpret(response: Response): Promise<OwnAssetsOutcome> {
  // El cuerpo de un error no se lee: nunca llega a la pantalla
  if (response.status === 401) return { kind: "expired" };
  if (response.status === 429) return { kind: "failed", reason: "throttled" };
  if (response.status !== 200) return { kind: "failed", reason: "server" };
  const list = parseOwnAssetList(await readJson(response));
  return list ? { kind: "loaded", list } : { kind: "failed", reason: "invalid" };
}

export function createOwnAssetsFetcher<Handle>(options: FetcherOptions<Handle>) {
  const { fetch, setTimer, clearTimer, timeoutMs } = options;

  return async function fetchList(signal?: AbortSignal): Promise<OwnAssetsOutcome> {
    try {
      return await runWithTimeout(
        { signal, timeoutMs, setTimer, clearTimer, onTimeout: () => new OwnAssetsTimeoutError() },
        async (inner) => interpret(await send(fetch, { credentials: "same-origin", signal: inner })),
      );
    } catch (error) {
      // Un AbortError de quien pidió y cualquier error del código salen tal cual
      if (error instanceof OwnAssetsTimeoutError) return { kind: "failed", reason: "timeout" };
      if (error instanceof OwnAssetsNetworkError) return { kind: "failed", reason: "network" };
      throw error;
    }
  };
}

export const fetchOwnAssets = createOwnAssetsFetcher({
  fetch: (input, init) => fetch(input, init),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
  timeoutMs: REQUEST_TIMEOUT_MS,
});
