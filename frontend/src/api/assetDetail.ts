import { z } from "zod";

import type { components } from "./schema.gen";
import { readJsonOrUndefined } from "./http";
import {
  classifyFailure,
  HttpStatusError,
  requestAssets,
  RequestTimeoutError,
  type FailureKind,
  type FetchInit,
} from "./publicAssets";
import { runWithTimeout } from "./timeout";
import { InvalidResponseError, publicAssetSchema } from "./validate";

type PublicAssetDetail = components["schemas"]["PublicAssetDetail"];

export const MAX_PHOTOS = 10;

const REQUEST_TIMEOUT_MS = 10_000;
const MAX_DESCRIPTION_LENGTH = 4000;
const MAX_PHOTO_SIDE = 10_000;

type Fetch = (input: string, init: FetchInit) => Promise<Response>;

const { title, category_slug, category_name, price, currency, price_unit, privacy_radius } =
  publicAssetSchema.shape;

export const photoSchema = z.strictObject({
  public_id: z.uuidv4(),
  width: z.number().int().min(1).max(MAX_PHOTO_SIDE),
  height: z.number().int().min(1).max(MAX_PHOTO_SIDE),
});

// Los máximos de texto son más holgados que los del servidor para no rechazar la ficha si el backend sube un límite
export const assetDetailSchema = z.strictObject({
  title,
  category_slug,
  category_name,
  description: z
    .string()
    .max(MAX_DESCRIPTION_LENGTH)
    .refine((value) => value.trim().length > 0),
  price,
  currency,
  price_unit,
  privacy_radius,
  photos: z
    .array(photoSchema)
    .max(MAX_PHOTOS)
    .refine((photos) => new Set(photos.map((photo) => photo.public_id)).size === photos.length),
});

export type AssetDetail = z.infer<typeof assetDetailSchema>;

export type AssetDetailOutcome =
  | { status: "loaded"; detail: AssetDetail }
  | { status: "notFound" }
  | { status: "failed"; reason: FailureKind };

type FetcherOptions<Handle> = {
  fetch: Fetch;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  timeoutMs: number;
};

// Si algo falla, la ficha entera es inválida; el error no lleva ni los valores ni los problemas de Zod
function parseAssetDetail(json: unknown): AssetDetail {
  const parsed = assetDetailSchema.safeParse(json);
  if (!parsed.success) throw new InvalidResponseError();
  // Comprueba en compilación que el esquema cabe en el tipo generado
  return parsed.data satisfies PublicAssetDetail;
}

export function createAssetDetailFetcher<Handle>(options: FetcherOptions<Handle>) {
  const { fetch, setTimer, clearTimer, timeoutMs } = options;

  return async function fetchDetail(assetId: string, signal: AbortSignal): Promise<AssetDetailOutcome> {
    try {
      return await runWithTimeout(
        {
          signal,
          timeoutMs,
          setTimer,
          clearTimer,
          onTimeout: () => new RequestTimeoutError(),
        },
        async (inner) => {
          const response = await requestAssets(fetch, `/api/v1/public/assets/${encodeURIComponent(assetId)}/`, {
            credentials: "omit",
            signal: inner,
          });
          // El cuerpo de un error no se lee: nunca llega a la pantalla
          if (response.status === 404) return { status: "notFound" } as const;
          if (response.status !== 200) throw new HttpStatusError(response.status);
          return { status: "loaded", detail: parseAssetDetail(await readJsonOrUndefined(response)) } as const;
        },
      );
    } catch (error) {
      // Solo clasifica causas conocidas; un error inesperado o un AbortError se propagan
      return { status: "failed", reason: classifyFailure(error) };
    }
  };
}

export const fetchAssetDetail = createAssetDetailFetcher({
  fetch: (input, init) => fetch(input, init),
  setTimer: (callback, ms) => setTimeout(callback, ms),
  clearTimer: (handle) => clearTimeout(handle),
  timeoutMs: REQUEST_TIMEOUT_MS,
});
