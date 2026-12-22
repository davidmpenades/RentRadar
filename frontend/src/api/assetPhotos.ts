import { z } from "zod";

import type { components } from "./schema.gen";
import { createWriteClient, writeClient, type ResponseReader, type WriteFetchInit } from "./writeClient";

type PhotoContract = components["schemas"]["Photo"];

// Los códigos que el cliente sabe explicar. Los de campo salen de `invalid_fields`; el resto, del estado y del contrato general
const FIELD_CODES = [
  "file_required",
  "file_too_many",
  "file_too_large",
  "file_corrupt",
  "file_format_unsupported",
  "file_unprocessable",
  "image_too_large",
  "crop_required",
  "crop_not_integer",
  "crop_negative",
  "crop_outside_image",
  "crop_aspect_invalid",
  "crop_too_small",
  "field_repeated",
  "field_unknown",
  "asset_id_invalid",
  "photo_id_invalid",
] as const;

export const PHOTO_FAILURE_CODES = [
  ...FIELD_CODES,
  "photo_limit_reached",
  "service_busy",
  "throttled",
  "payload_too_large",
  "not_authenticated",
  "csrf_failed",
  "forbidden",
  "not_found",
  "internal_error",
  // Del cliente: sin conexión, plazo vencido, respuesta con otra forma y causa que no conoce
  "network",
  "timeout",
  "invalid_response",
  "unrecognized",
] as const;

export type PhotoFailureCode = (typeof PHOTO_FAILURE_CODES)[number];

export type PhotoFailure = { code: PhotoFailureCode; retryAfterSeconds?: number };

export type UploadedPhoto = { publicId: string; width: number; height: number };

// «unknown» es la respuesta perdida: la foto pudo guardarse y no se reintenta sola
export type UploadOutcome =
  | { kind: "uploaded"; photo: UploadedPhoto }
  | { kind: "failed"; failure: PhotoFailure }
  | { kind: "unknown" };

export type DeleteOutcome = { kind: "deleted" } | { kind: "failed"; failure: PhotoFailure };

// El JPEG que preparó este mismo cliente, con las medidas con las que se dibujó
export type PhotoToUpload = { blob: Blob; width: number; height: number };

export const UPLOAD_TIMEOUT_MS = 30_000;
export const DELETE_TIMEOUT_MS = 10_000;
// nginx no manda Retry-After en su 429: se espera lo mismo siempre
export const PROXY_THROTTLE_SECONDS = 10;
const MAX_RETRY_AFTER_SECONDS = 86_400;
// El nombre original del fichero puede llevar datos personales: nunca viaja
const UPLOAD_FILE_NAME = "photo.jpg";
const PUBLIC_ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

const uploadedPhotoSchema = z.strictObject({
  id: z.uuidv4(),
  width: z.int().min(400).max(1600),
  height: z.int().min(300).max(1200),
});

function failed(code: PhotoFailureCode): { kind: "failed"; failure: PhotoFailure } {
  return { kind: "failed", failure: { code } };
}

function isFieldCode(value: string): value is (typeof FIELD_CODES)[number] {
  return (FIELD_CODES as readonly string[]).includes(value);
}

// Los identificadores salen de la API ya validados; si alguno no tiene la forma de un UUID es un error del código
export function assertPublicId(value: string): void {
  if (!PUBLIC_ID.test(value)) throw new RangeError("El identificador no es un UUID");
}

// Lo que se sube lo generó este cliente: si no cumple el contrato es un error del código, no una respuesta del servidor
function assertPreparedPhoto(photo: PhotoToUpload): void {
  const { blob, width, height } = photo;
  const inRange = Number.isInteger(width) && Number.isInteger(height) && width >= 400 && width <= 1600 && height >= 300 && height <= 1200;
  if (blob.type !== "image/jpeg" || !inRange || Math.abs(3 * width - 4 * height) > 3) {
    throw new RangeError("La foto preparada no cumple el contrato de subida");
  }
}

function uploadForm(photo: PhotoToUpload): FormData {
  const form = new FormData();
  form.append("file", photo.blob, UPLOAD_FILE_NAME);
  form.append("crop_left", "0");
  form.append("crop_top", "0");
  form.append("crop_width", String(photo.width));
  form.append("crop_height", String(photo.height));
  return form;
}

async function throttledFailure(reader: ResponseReader): Promise<PhotoFailure> {
  // El 429 del proxy no es JSON; el de la aplicación lleva la espera en el cuerpo
  if ((await reader.json()) === undefined) return { code: "throttled", retryAfterSeconds: PROXY_THROTTLE_SECONDS };
  const error = await reader.apiError();
  if (error?.code !== "throttled") return { code: "invalid_response" };
  const seconds = error.retry_after ?? PROXY_THROTTLE_SECONDS;
  if (seconds > MAX_RETRY_AFTER_SECONDS) return { code: "invalid_response" };
  return { code: "throttled", retryAfterSeconds: seconds };
}

async function fieldFailure(reader: ResponseReader): Promise<PhotoFailure> {
  const error = await reader.apiError();
  if (error === null) return { code: "invalid_response" };
  const codes = Object.values(error.params ?? {}).flat();
  return { code: codes.find(isFieldCode) ?? "unrecognized" };
}

// El cuerpo de un 401, un 413 o un fallo del servidor no se lee: nunca llega a la pantalla
export async function failureOf(reader: ResponseReader): Promise<PhotoFailure> {
  const { status } = reader;
  if (status === 400) return fieldFailure(reader);
  if (status === 401) return { code: "not_authenticated" };
  if (status === 403) return { code: "forbidden" };
  if (status === 404) return { code: "not_found" };
  if (status === 409) return { code: (await reader.apiError())?.code === "photo_limit_reached" ? "photo_limit_reached" : "unrecognized" };
  if (status === 413) return { code: "payload_too_large" };
  if (status === 429) return throttledFailure(reader);
  if (status === 503) return { code: "service_busy" };
  if (status >= 500) return { code: "internal_error" };
  return { code: "invalid_response" };
}

async function interpretUpload(reader: ResponseReader): Promise<UploadOutcome> {
  if (reader.status === 201) {
    const parsed = uploadedPhotoSchema.safeParse(await reader.json());
    // El servidor la guardó aunque la respuesta no se pueda leer: no es un fallo
    if (!parsed.success) return { kind: "unknown" };
    const photo: PhotoContract = parsed.data;
    return { kind: "uploaded", photo: { publicId: photo.id, width: photo.width, height: photo.height } };
  }
  // El proxy se rindió esperando a la aplicación, que pudo terminar después
  if (reader.status === 502 || reader.status === 504) return { kind: "unknown" };
  return { kind: "failed", failure: await failureOf(reader) };
}

async function interpretDelete(reader: ResponseReader): Promise<DeleteOutcome> {
  if (reader.status === 204) return { kind: "deleted" };
  return { kind: "failed", failure: await failureOf(reader) };
}

type ClientOptions<Handle> = {
  fetch: (input: string, init: WriteFetchInit) => Promise<Response>;
  readCookies: () => string;
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
};

export type AssetPhotosClient = ReturnType<typeof createAssetPhotosClient>;

export function createAssetPhotosClient<Handle>(options: ClientOptions<Handle>) {
  const { execute } = createWriteClient(options);
  return createClient(execute);
}

type Execute = typeof writeClient.execute;

function createClient(execute: Execute) {
  async function upload(assetId: string, photo: PhotoToUpload, signal?: AbortSignal): Promise<UploadOutcome> {
    assertPublicId(assetId);
    assertPreparedPhoto(photo);
    const outcome = await execute(
      { method: "POST", url: `/api/v1/assets/${assetId}/photos/`, form: uploadForm(photo), timeoutMs: UPLOAD_TIMEOUT_MS },
      interpretUpload,
      signal,
    );
    if (!("reason" in outcome)) return outcome;
    // Sin red o con el plazo vencido no se sabe si el servidor llegó a guardarla
    return outcome.reason === "csrf" ? failed("csrf_failed") : { kind: "unknown" };
  }

  async function remove(assetId: string, photoId: string, signal?: AbortSignal): Promise<DeleteOutcome> {
    assertPublicId(assetId);
    assertPublicId(photoId);
    const outcome = await execute(
      { method: "DELETE", url: `/api/v1/assets/${assetId}/photos/${photoId}/`, timeoutMs: DELETE_TIMEOUT_MS },
      interpretDelete,
      signal,
    );
    if (!("reason" in outcome)) return outcome;
    return failed(outcome.reason === "csrf" ? "csrf_failed" : outcome.reason);
  }

  return { upload, remove };
}

export const assetPhotosClient = createClient(writeClient.execute);
