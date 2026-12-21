import { isValidFrame, rotatedSize, type Frame, type Size, type Turns } from "./frame";
import {
  parsePrepareRequest,
  WORKING_LONG_SIDE,
  type PhotoBitmap,
  type PrepareResponse,
} from "./prepareProtocol";
import { renderFrame, type RenderPorts } from "./renderFrame";

// Lo que cambia entre el Worker y el hilo principal: cómo se descodifica y en qué lienzo se dibuja
export type SessionPorts<Bitmap extends PhotoBitmap> = {
  // createImageBitmap con la orientación del fichero
  decode(file: Blob): Promise<Bitmap>;
  shrink(bitmap: Bitmap, size: Size): Promise<Bitmap>;
  render: RenderPorts<Bitmap>;
};

export type OpenResult<Bitmap> =
  | { kind: "opened"; size: Size; working: Bitmap }
  | { kind: "failed"; reason: "unreadable" };

export type RenderOutcome =
  | { kind: "rendered"; blob: Blob; width: number; height: number }
  | { kind: "failed"; reason: "cannotPrepare" };

export function workingSize(size: Size): Size {
  const factor = Math.min(1, WORKING_LONG_SIDE / Math.max(size.width, size.height));
  return {
    width: Math.max(1, Math.round(size.width * factor)),
    height: Math.max(1, Math.round(size.height * factor)),
  };
}

export type PhotoSession<Bitmap extends PhotoBitmap> = ReturnType<typeof createPhotoSession<Bitmap>>;

// Una sesión descodifica la foto una vez y conserva el original hasta cerrarla
export function createPhotoSession<Bitmap extends PhotoBitmap>(ports: SessionPorts<Bitmap>) {
  let original: Bitmap | null = null;

  function close(): void {
    original?.close();
    original = null;
  }

  async function open(file: Blob): Promise<OpenResult<Bitmap>> {
    close();
    let decoded: Bitmap | null = null;
    let kept = false;
    try {
      decoded = await ports.decode(file);
      const size = { width: decoded.width, height: decoded.height };
      if (size.width < 1 || size.height < 1) return { kind: "failed", reason: "unreadable" };
      const working = await ports.shrink(decoded, workingSize(size));
      original = decoded;
      kept = true;
      return { kind: "opened", size, working };
    } catch {
      // El motivo del navegador no se muestra: puede llevar el nombre del fichero
      return { kind: "failed", reason: "unreadable" };
    } finally {
      if (!kept) decoded?.close();
    }
  }

  async function render(frame: Frame, turns: Turns): Promise<RenderOutcome> {
    if (original === null) return { kind: "failed", reason: "cannotPrepare" };
    const bitmap = { width: original.width, height: original.height };
    if (!isValidFrame(frame, rotatedSize(bitmap, turns))) return { kind: "failed", reason: "cannotPrepare" };
    try {
      const result = await renderFrame(ports.render, original, frame, turns);
      if (result.kind === "cannotPrepare") return { kind: "failed", reason: "cannotPrepare" };
      return { kind: "rendered", blob: result.blob, width: result.width, height: result.height };
    } catch {
      return { kind: "failed", reason: "cannotPrepare" };
    }
  }

  return { open, render, close };
}

// El Worker traduce cada mensaje en una operación de la sesión y contesta con la respuesta del protocolo
export async function answerPrepareRequest<Bitmap extends PhotoBitmap>(
  session: PhotoSession<Bitmap>,
  data: unknown,
): Promise<PrepareResponse<Bitmap>> {
  const request = parsePrepareRequest(data);
  if (request === null) return { type: "failed", reason: "cannotPrepare" };
  if (request.type === "open") {
    const opened = await session.open(request.file);
    return opened.kind === "opened"
      ? { type: "opened", size: opened.size, working: opened.working }
      : { type: "failed", reason: opened.reason };
  }
  const rendered = await session.render(request.frame, request.turns);
  return rendered.kind === "rendered"
    ? { type: "rendered", blob: rendered.blob, width: rendered.width, height: rendered.height }
    : { type: "failed", reason: rendered.reason };
}
