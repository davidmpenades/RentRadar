import { z } from "zod";

import { isAssetId } from "../app/route";
import { failureOf, type PhotoFailureCode } from "./assetPhotos";
import { createWriteClient, writeClient, type ResponseReader, type WriteFetchInit } from "./writeClient";

export type NewAsset = {
  category: string;
  title: string;
  description: string;
  price: string;
  price_unit: string;
  privacy_radius: number;
  latitude: number;
  longitude: number;
};

export type CreateFailureCode = PhotoFailureCode | "invalid_fields" | "asset_limit_reached";

export type CreateFailure = {
  code: CreateFailureCode;
  retryAfterSeconds?: number;
  // Solo con invalid_fields: los códigos de cada campo, nunca lo que se escribió
  fields?: Record<string, string[]>;
};

export type CreateOutcome = { kind: "created"; publicId: string } | { kind: "failed"; failure: CreateFailure };

export const CREATE_TIMEOUT_MS = 10_000;

const createdSchema = z.strictObject({ public_id: z.string().refine(isAssetId) });

const failed = (failure: CreateFailure): CreateOutcome => ({ kind: "failed", failure });

async function interpretCreate(reader: ResponseReader): Promise<CreateOutcome> {
  if (reader.status === 201) {
    const parsed = createdSchema.safeParse(await reader.json());
    return parsed.success ? { kind: "created", publicId: parsed.data.public_id } : failed({ code: "invalid_response" });
  }
  if (reader.status === 400) {
    const error = await reader.apiError();
    if (error?.code !== "invalid_fields") return failed({ code: "unrecognized" });
    const fields = Object.fromEntries(Object.entries(error.params ?? {}).map(([field, codes]) => [field, [codes].flat()]));
    return failed({ code: "invalid_fields", fields });
  }
  if (reader.status === 409) {
    const code = (await reader.apiError())?.code === "asset_limit_reached" ? "asset_limit_reached" : "unrecognized";
    return failed({ code });
  }
  return failed(await failureOf(reader));
}

type ClientOptions<Handle> = {
  fetch: (input: string, init: WriteFetchInit) => Promise<Response>;
  readCookies: () => string;
  refreshSession: () => Promise<unknown>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
};

export function createAssetClient<Handle>(options: ClientOptions<Handle>) {
  return createClient(createWriteClient(options).execute);
}

function createClient(execute: typeof writeClient.execute) {
  // Si la respuesta se pierde no se sabe si se creó: repetirlo lo decide la persona
  async function create(body: NewAsset, signal?: AbortSignal): Promise<CreateOutcome> {
    const outcome = await execute(
      { method: "POST", url: "/api/v1/assets/", json: body, timeoutMs: CREATE_TIMEOUT_MS },
      interpretCreate,
      signal,
    );
    if (!("reason" in outcome)) return outcome;
    return failed({ code: outcome.reason === "csrf" ? "csrf_failed" : outcome.reason });
  }

  return { create };
}

export const assetClient = createClient(writeClient.execute);
