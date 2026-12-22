import { assertPublicId, failureOf, type PhotoFailureCode } from "./assetPhotos";
import { createWriteClient, writeClient, type ResponseReader, type WriteFetchInit } from "./writeClient";

// Los códigos de las fotos que también pueden darse al publicar, más el propio de publicar
export type PublishFailureCode = PhotoFailureCode | "photos_required";

export type PublishFailure = { code: PublishFailureCode; retryAfterSeconds?: number };

// Publicar un bien activo es idempotente: ante cualquier fallo se puede repetir sin riesgo
export type PublishOutcome = { kind: "published" } | { kind: "failed"; failure: PublishFailure };

export const PUBLISH_TIMEOUT_MS = 10_000;

async function interpretPublish(reader: ResponseReader): Promise<PublishOutcome> {
  if (reader.status === 204) return { kind: "published" };
  if (reader.status === 409) {
    const code = (await reader.apiError())?.code === "photos_required" ? "photos_required" : "unrecognized";
    return { kind: "failed", failure: { code } };
  }
  return { kind: "failed", failure: await failureOf(reader) };
}

type ClientOptions<Handle> = {
  fetch: (input: string, init: WriteFetchInit) => Promise<Response>;
  readCookies: () => string;
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
};

export function createPublishClient<Handle>(options: ClientOptions<Handle>) {
  return createClient(createWriteClient(options).execute);
}

type Execute = typeof writeClient.execute;

function createClient(execute: Execute) {
  // Sin cuerpo: el servidor solo activa el bien, nunca acepta otro estado
  async function publish(assetId: string, signal?: AbortSignal): Promise<PublishOutcome> {
    assertPublicId(assetId);
    const outcome = await execute(
      { method: "POST", url: `/api/v1/assets/${assetId}/publish/`, timeoutMs: PUBLISH_TIMEOUT_MS },
      interpretPublish,
      signal,
    );
    if (!("reason" in outcome)) return outcome;
    return { kind: "failed", failure: { code: outcome.reason === "csrf" ? "csrf_failed" : outcome.reason } };
  }

  return { publish };
}

export const publishAssetClient = createClient(writeClient.execute);
