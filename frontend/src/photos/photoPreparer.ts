import type { Frame, Size, Turns } from "./frame";
import { decodeImage, documentRenderPorts, shrinkImage } from "./imagePorts";
import { createPhotoSession, type SessionPorts } from "./photoSession";
import {
  parsePrepareResponse,
  type PhotoBitmap,
  type PrepareFailureReason,
  type PrepareRequest,
  type PrepareResponse,
} from "./prepareProtocol";

export type PreparedPhoto = { blob: Blob; width: number; height: number };

export type PrepareOutcome = { kind: "prepared"; photo: PreparedPhoto } | { kind: "failed"; reason: PrepareFailureReason };

// Una foto abierta: su tamaño orientado, la copia reducida para el editor y la preparación del JPEG.
// Quien la abre la descarta al terminar, cancelar o sustituirla.
export type OpenedPhoto<Bitmap> = {
  readonly size: Size;
  readonly working: Bitmap;
  prepare(frame: Frame, turns: Turns): Promise<PrepareOutcome>;
  dispose(): void;
};

export type OpenOutcome<Bitmap> =
  | { kind: "opened"; photo: OpenedPhoto<Bitmap> }
  | { kind: "failed"; reason: PrepareFailureReason };

export type PreparerMode = "worker" | "mainThread" | "unavailable";

// El Worker visto desde fuera: cada evento por separado, para poder probarlos uno a uno
export type WorkerPort = {
  post(message: PrepareRequest): void;
  onMessage(listener: (data: unknown) => void): void;
  onError(listener: () => void): void;
  onMessageError(listener: () => void): void;
  terminate(): void;
};

export type PreparerEnvironment<Bitmap extends PhotoBitmap> = {
  hasImageBitmap(): boolean;
  canUseWorker(): boolean;
  createWorker(): WorkerPort;
  mainThread: SessionPorts<Bitmap>;
};

type Reply = PrepareResponse | "broken";

// Un canal con el Worker donde solo hay una petición en vuelo; cualquier fallo del Worker lo rompe
function connect(worker: WorkerPort) {
  let waiting: ((reply: Reply) => void) | null = null;
  let closed = false;

  const settle = (reply: Reply) => {
    const resolve = waiting;
    waiting = null;
    resolve?.(reply);
  };
  worker.onMessage((data) => {
    if (!closed) settle(parsePrepareResponse(data) ?? "broken");
  });
  worker.onError(() => {
    if (!closed) settle("broken");
  });
  worker.onMessageError(() => {
    if (!closed) settle("broken");
  });

  return {
    request(message: PrepareRequest): Promise<Reply> {
      if (closed) return Promise.resolve("broken");
      return new Promise<Reply>((resolve) => {
        waiting = resolve;
        worker.post(message);
      });
    },
    close(): void {
      if (closed) return;
      closed = true;
      settle("broken");
      worker.terminate();
    },
  };
}

type PhotoParts<Bitmap extends PhotoBitmap> = {
  size: Size;
  working: Bitmap;
  render(frame: Frame, turns: Turns): Promise<PrepareOutcome>;
  release(): void;
};

// Lo común a las dos formas de preparar: descartar una sola vez y una preparación a la vez
function openedPhoto<Bitmap extends PhotoBitmap>(parts: PhotoParts<Bitmap>): OpenedPhoto<Bitmap> {
  let disposed = false;
  let preparing = false;
  return {
    size: parts.size,
    working: parts.working,
    async prepare(frame, turns) {
      if (disposed) return { kind: "failed", reason: "cannotPrepare" };
      if (preparing) throw new Error("Ya hay una preparación en curso");
      preparing = true;
      try {
        return await parts.render(frame, turns);
      } finally {
        preparing = false;
      }
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      parts.release();
      parts.working.close();
    },
  };
}

function prepareOutcomeOf(reply: Reply): PrepareOutcome {
  if (reply === "broken") return { kind: "failed", reason: "cannotPrepare" };
  if (reply.type === "rendered") return { kind: "prepared", photo: { blob: reply.blob, width: reply.width, height: reply.height } };
  if (reply.type === "failed") return { kind: "failed", reason: reply.reason };
  return { kind: "failed", reason: "cannotPrepare" };
}

export function createPhotoPreparer<Bitmap extends PhotoBitmap>(environment: PreparerEnvironment<Bitmap>) {
  const mode: PreparerMode = !environment.hasImageBitmap()
    ? "unavailable"
    : environment.canUseWorker()
      ? "worker"
      : "mainThread";

  async function openInWorker(file: Blob, signal?: AbortSignal): Promise<OpenOutcome<Bitmap>> {
    signal?.throwIfAborted();
    const channel = connect(environment.createWorker());
    let onAbort = () => undefined;
    const aborted = new Promise<never>((_resolve, reject) => {
      onAbort = () => {
        // Primero se rechaza: cerrar el canal resolvería antes la petición pendiente
        reject(signal?.reason);
        channel.close();
      };
      signal?.addEventListener("abort", onAbort, { once: true });
    });
    try {
      const reply = await Promise.race([channel.request({ type: "open", file }), aborted]);
      if (reply === "broken" || reply.type === "rendered") {
        channel.close();
        return { kind: "failed", reason: "unreadable" };
      }
      if (reply.type === "failed") {
        channel.close();
        return { kind: "failed", reason: reply.reason };
      }
      const working = reply.working as Bitmap;
      const photo = openedPhoto<Bitmap>({
        size: reply.size,
        working,
        render: async (frame, turns) => {
          const answer = await channel.request({ type: "render", frame, turns });
          // Un Worker roto no sirve para otra foto ni para otro intento
          if (answer === "broken" || answer.type === "opened") channel.close();
          return prepareOutcomeOf(answer);
        },
        release: () => channel.close(),
      });
      return { kind: "opened", photo };
    } finally {
      signal?.removeEventListener("abort", onAbort);
    }
  }

  async function openInMainThread(file: Blob, signal?: AbortSignal): Promise<OpenOutcome<Bitmap>> {
    signal?.throwIfAborted();
    const session = createPhotoSession(environment.mainThread);
    const opened = await session.open(file);
    if (opened.kind === "failed") return opened;
    if (signal?.aborted) {
      session.close();
      opened.working.close();
      throw signal.reason;
    }
    const photo = openedPhoto<Bitmap>({
      size: opened.size,
      working: opened.working,
      render: async (frame, turns) => {
        const rendered = await session.render(frame, turns);
        if (rendered.kind === "failed") return rendered;
        return { kind: "prepared", photo: { blob: rendered.blob, width: rendered.width, height: rendered.height } };
      },
      release: () => session.close(),
    });
    return { kind: "opened", photo };
  }

  return {
    mode,
    async open(file: Blob, signal?: AbortSignal): Promise<OpenOutcome<Bitmap>> {
      if (mode === "unavailable") return { kind: "failed", reason: "cannotPrepare" };
      return mode === "worker" ? openInWorker(file, signal) : openInMainThread(file, signal);
    },
  };
}

// Las comprobaciones van en un try: un navegador sin lienzo fuera de pantalla lanza en vez de devolver falso
function hasImageBitmap(): boolean {
  try {
    return typeof createImageBitmap === "function";
  } catch {
    return false;
  }
}

function canUseWorker(): boolean {
  try {
    return typeof Worker === "function" && new OffscreenCanvas(1, 1).getContext("2d") !== null;
  } catch {
    return false;
  }
}

function createBrowserWorker(): WorkerPort {
  const worker = new Worker(new URL("./preparePhoto.worker.ts", import.meta.url), { type: "module" });
  return {
    post: (message) => worker.postMessage(message),
    onMessage: (listener) => worker.addEventListener("message", (event) => listener(event.data)),
    onError: (listener) => worker.addEventListener("error", () => listener()),
    onMessageError: (listener) => worker.addEventListener("messageerror", () => listener()),
    terminate: () => worker.terminate(),
  };
}

export function createBrowserPhotoPreparer() {
  return createPhotoPreparer<ImageBitmap>({
    hasImageBitmap,
    canUseWorker,
    createWorker: createBrowserWorker,
    mainThread: { decode: decodeImage, shrink: shrinkImage, render: documentRenderPorts },
  });
}
