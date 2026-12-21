import { MAX_OUTPUT_WIDTH, MIN_FRAME_HEIGHT, MIN_FRAME_WIDTH, type Frame, type Size, type Turns } from "./frame";

// Los mensajes entre el hilo principal y el Worker. Cada lado valida lo que recibe del otro
export type PhotoBitmap = { readonly width: number; readonly height: number; close(): void };
export type PrepareFailureReason = "unreadable" | "cannotPrepare";

export type PrepareRequest = { type: "open"; file: Blob } | { type: "render"; frame: Frame; turns: Turns };

export type PrepareResponse<Bitmap extends PhotoBitmap = PhotoBitmap> =
  | { type: "opened"; size: Size; working: Bitmap }
  | { type: "rendered"; blob: Blob; width: number; height: number }
  | { type: "failed"; reason: PrepareFailureReason };

// La imagen de trabajo del editor mide como mucho esto por el lado largo
export const WORKING_LONG_SIDE = 2560;
const MAX_SIDE = 65_535;

const isRecord = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;
const isSide = (value: unknown): value is number => Number.isInteger(value) && (value as number) >= 1 && (value as number) <= MAX_SIDE;

function isTurns(value: unknown): value is Turns {
  return value === 0 || value === 1 || value === 2 || value === 3;
}

function isFrame(value: unknown): value is Frame {
  return (
    isRecord(value) && ["x", "y", "width", "height"].every((key) => Number.isFinite(value[key]) && Number.isInteger(value[key]))
  );
}

function isBitmap(value: unknown): value is PhotoBitmap {
  return (
    isRecord(value) &&
    isSide(value.width) &&
    isSide(value.height) &&
    Math.max(value.width, value.height) <= WORKING_LONG_SIDE &&
    typeof value.close === "function"
  );
}

export function parsePrepareRequest(data: unknown): PrepareRequest | null {
  if (!isRecord(data)) return null;
  if (data.type === "open") return data.file instanceof Blob ? { type: "open", file: data.file } : null;
  if (data.type === "render") {
    return isFrame(data.frame) && isTurns(data.turns) ? { type: "render", frame: data.frame, turns: data.turns } : null;
  }
  return null;
}

function isJpegOutput(width: unknown, height: unknown): boolean {
  return (
    Number.isInteger(width) &&
    Number.isInteger(height) &&
    (width as number) >= MIN_FRAME_WIDTH &&
    (width as number) <= MAX_OUTPUT_WIDTH &&
    (height as number) >= MIN_FRAME_HEIGHT &&
    4 * (height as number) === 3 * (width as number)
  );
}

export function parsePrepareResponse(data: unknown): PrepareResponse | null {
  if (!isRecord(data)) return null;
  if (data.type === "failed") {
    return data.reason === "unreadable" || data.reason === "cannotPrepare" ? { type: "failed", reason: data.reason } : null;
  }
  if (data.type === "opened") {
    const size = data.size;
    if (!isRecord(size) || !isSide(size.width) || !isSide(size.height) || !isBitmap(data.working)) return null;
    return { type: "opened", size: { width: size.width, height: size.height }, working: data.working };
  }
  if (data.type === "rendered") {
    if (!(data.blob instanceof Blob) || data.blob.type !== "image/jpeg" || !isJpegOutput(data.width, data.height)) return null;
    return { type: "rendered", blob: data.blob, width: data.width as number, height: data.height as number };
  }
  return null;
}
