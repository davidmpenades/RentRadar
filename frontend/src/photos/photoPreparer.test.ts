import { describe, expect, it } from "vitest";

import { createPhotoPreparer, type PreparerEnvironment, type WorkerPort } from "./photoPreparer";
import type { PrepareRequest } from "./prepareProtocol";

class FakeBitmap {
  closed = false;
  constructor(
    readonly width: number,
    readonly height: number,
  ) {}
  close(): void {
    this.closed = true;
  }
}

const FILE = new Blob(["foto"]);
const FRAME = { x: 0, y: 1932, width: 5152, height: 3864 };

class FakeWorker implements WorkerPort {
  posted: PrepareRequest[] = [];
  terminated = 0;
  private messageListener: ((data: unknown) => void) | null = null;
  private errorListener: (() => void) | null = null;
  private messageErrorListener: (() => void) | null = null;

  post(message: PrepareRequest): void {
    this.posted.push(message);
  }
  onMessage(listener: (data: unknown) => void): void {
    this.messageListener = listener;
  }
  onError(listener: () => void): void {
    this.errorListener = listener;
  }
  onMessageError(listener: () => void): void {
    this.messageErrorListener = listener;
  }
  terminate(): void {
    this.terminated += 1;
  }
  say(data: unknown): void {
    this.messageListener?.(data);
  }
  fail(): void {
    this.errorListener?.();
  }
  failMessage(): void {
    this.messageErrorListener?.();
  }
}

function setup(
  options: {
    imageBitmap?: boolean;
    offscreen?: boolean;
    decode?: () => Promise<FakeBitmap>;
    shrink?: () => Promise<FakeBitmap>;
  } = {},
) {
  const workers: FakeWorker[] = [];
  const mainBitmaps: FakeBitmap[] = [];
  let decodes = 0;
  const environment: PreparerEnvironment<FakeBitmap> = {
    hasImageBitmap: () => options.imageBitmap ?? true,
    canUseWorker: () => options.offscreen ?? true,
    createWorker: () => {
      const worker = new FakeWorker();
      workers.push(worker);
      return worker;
    },
    mainThread: {
      decode:
        options.decode ??
        (() => {
          decodes += 1;
          const bitmap = new FakeBitmap(5152, 7728);
          mainBitmaps.push(bitmap);
          return Promise.resolve(bitmap);
        }),
      shrink:
        options.shrink ??
        ((_bitmap, size) => {
          const bitmap = new FakeBitmap(size.width, size.height);
          mainBitmaps.push(bitmap);
          return Promise.resolve(bitmap);
        }),
      render: {
        createCanvas: () => ({
          context: {
            fillStyle: "",
            imageSmoothingEnabled: false,
            imageSmoothingQuality: "low",
            fillRect: () => undefined,
            setTransform: () => undefined,
            drawImage: () => undefined,
          },
          toJpeg: () => Promise.resolve(new Blob(["jpeg"], { type: "image/jpeg" })),
        }),
      },
    },
  };
  return {
    preparer: createPhotoPreparer(environment),
    workers,
    mainBitmaps,
    get decodes() {
      return decodes;
    },
  };
}

function opened(width = 1707, height = 2560) {
  return { type: "opened", size: { width: 5152, height: 7728 }, working: new FakeBitmap(width, height) };
}

const rendered = () => ({ type: "rendered", blob: new Blob(["j"], { type: "image/jpeg" }), width: 1600, height: 1200 });

describe("elegir dónde preparar", () => {
  it("con descodificador y lienzo fuera de pantalla usa el Worker", () => {
    expect(setup().preparer.mode).toBe("worker");
  });

  it("sin lienzo fuera de pantalla vuelve al hilo principal", () => {
    expect(setup({ offscreen: false }).preparer.mode).toBe("mainThread");
  });

  it("sin createImageBitmap no hay forma de preparar", () => {
    expect(setup({ imageBitmap: false, offscreen: true }).preparer.mode).toBe("unavailable");
  });

  it("sin createImageBitmap abrir da cannotPrepare sin crear Worker ni leer el fichero", async () => {
    const { preparer, workers, decodes } = setup({ imageBitmap: false });

    expect(await preparer.open(FILE)).toEqual({ kind: "failed", reason: "cannotPrepare" });
    expect(workers).toHaveLength(0);
    expect(decodes).toBe(0);
  });

  it("el hilo principal no crea ningún Worker", async () => {
    const { preparer, workers } = setup({ offscreen: false });

    const outcome = await preparer.open(FILE);

    expect(outcome.kind).toBe("opened");
    expect(workers).toHaveLength(0);
  });
});

describe("con Worker", () => {
  it("manda el fichero al Worker y devuelve el tamaño y la imagen de trabajo", async () => {
    const { preparer, workers } = setup();

    const pending = preparer.open(FILE);
    expect(workers).toHaveLength(1);
    expect(workers[0]?.posted).toEqual([{ type: "open", file: FILE }]);
    workers[0]?.say(opened());
    const outcome = await pending;

    expect(outcome.kind).toBe("opened");
    if (outcome.kind === "opened") {
      expect(outcome.photo.size).toEqual({ width: 5152, height: 7728 });
      expect(outcome.photo.working).toMatchObject({ width: 1707, height: 2560 });
    }
  });

  it("prepara pidiendo el marco y el giro y devuelve el JPEG", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(opened());
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    const preparing = outcome.photo.prepare(FRAME, 1);
    expect(workers[0]?.posted[1]).toEqual({ type: "render", frame: FRAME, turns: 1 });
    workers[0]?.say(rendered());

    expect(await preparing).toMatchObject({ kind: "prepared", photo: { width: 1600, height: 1200 } });
  });

  it("el fallo del Worker al abrir es ilegible y termina el Worker", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say({ type: "failed", reason: "unreadable" });

    expect(await pending).toEqual({ kind: "failed", reason: "unreadable" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it("un evento error del Worker es ilegible y lo termina", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.fail();

    expect(await pending).toEqual({ kind: "failed", reason: "unreadable" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it("un evento messageerror del Worker es ilegible y lo termina", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.failMessage();

    expect(await pending).toEqual({ kind: "failed", reason: "unreadable" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it.each([
    ["una cadena", "hola"],
    ["un tipo desconocido", { type: "otra-cosa" }],
    ["una foto abierta sin imagen", { type: "opened", size: { width: 10, height: 10 } }],
    ["un JPEG de otro tipo", { type: "rendered", blob: new Blob(["x"], { type: "image/png" }), width: 800, height: 600 }],
  ])("%s del Worker rompe el protocolo: ilegible y Worker terminado", async (_name, data) => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(data);

    expect(await pending).toEqual({ kind: "failed", reason: "unreadable" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it("una respuesta de preparar mientras se abre rompe el protocolo", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(rendered());

    expect(await pending).toEqual({ kind: "failed", reason: "unreadable" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it("un error del Worker al preparar no se puede preparar y lo termina", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(opened());
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    const preparing = outcome.photo.prepare(FRAME, 0);
    workers[0]?.fail();

    expect(await preparing).toEqual({ kind: "failed", reason: "cannotPrepare" });
    expect(workers[0]?.terminated).toBe(1);
  });

  it("el fallo de preparar que manda el Worker se devuelve tal cual", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(opened());
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    const preparing = outcome.photo.prepare(FRAME, 0);
    workers[0]?.say({ type: "failed", reason: "cannotPrepare" });

    expect(await preparing).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });

  it("descartar termina el Worker una sola vez y cierra la imagen de trabajo", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    const message = opened();
    workers[0]?.say(message);
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    outcome.photo.dispose();
    outcome.photo.dispose();

    expect(workers[0]?.terminated).toBe(1);
    expect(message.working.closed).toBe(true);
  });

  it("tras descartar, ni un mensaje tardío ni preparar tienen efecto", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(opened());
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");
    outcome.photo.dispose();

    workers[0]?.say(rendered());
    workers[0]?.fail();

    expect(await outcome.photo.prepare(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
    expect(workers[0]?.posted).toHaveLength(1);
  });

  it("no admite dos preparaciones a la vez", async () => {
    const { preparer, workers } = setup();
    const pending = preparer.open(FILE);
    workers[0]?.say(opened());
    const outcome = await pending;
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    void outcome.photo.prepare(FRAME, 0);

    await expect(outcome.photo.prepare(FRAME, 0)).rejects.toThrow();
  });

  it("cancelar mientras se abre termina el Worker y rechaza con el motivo", async () => {
    const { preparer, workers } = setup();
    const controller = new AbortController();
    const pending = preparer.open(FILE, controller.signal);
    const reason = new DOMException("cancelado", "AbortError");

    controller.abort(reason);

    await expect(pending).rejects.toBe(reason);
    expect(workers[0]?.terminated).toBe(1);
  });

  it("una señal ya cancelada no crea el Worker", async () => {
    const { preparer, workers } = setup();
    const controller = new AbortController();
    controller.abort(new DOMException("cancelado", "AbortError"));

    await expect(preparer.open(FILE, controller.signal)).rejects.toThrow();
    expect(workers).toHaveLength(0);
  });

  it("cada foto usa su propio Worker", async () => {
    const { preparer, workers } = setup();
    const first = preparer.open(FILE);
    workers[0]?.say(opened());
    await first;
    const second = preparer.open(FILE);
    workers[1]?.say(opened());
    await second;

    expect(workers).toHaveLength(2);
  });
});

describe("en el hilo principal", () => {
  it("descodifica, devuelve la copia de trabajo y prepara el JPEG", async () => {
    const { preparer } = setup({ offscreen: false });

    const outcome = await preparer.open(FILE);
    if (outcome.kind !== "opened") throw new Error("no se abrió");

    expect(outcome.photo.size).toEqual({ width: 5152, height: 7728 });
    expect(outcome.photo.working).toMatchObject({ width: 1707, height: 2560 });
    expect(await outcome.photo.prepare(FRAME, 0)).toMatchObject({ kind: "prepared", photo: { width: 1600, height: 1200 } });
  });

  it("el rechazo de createImageBitmap es ilegible", async () => {
    const { preparer } = setup({ offscreen: false, decode: () => Promise.reject(new DOMException("x", "InvalidStateError")) });

    expect(await preparer.open(FILE)).toEqual({ kind: "failed", reason: "unreadable" });
  });

  it("descartar cierra el original y la copia de trabajo, una sola vez", async () => {
    const { preparer, mainBitmaps } = setup({ offscreen: false });
    const outcome = await preparer.open(FILE);
    if (outcome.kind !== "opened") throw new Error("no se abrió");
    expect(mainBitmaps.map((bitmap) => bitmap.closed)).toEqual([false, false]);

    outcome.photo.dispose();
    outcome.photo.dispose();

    expect(mainBitmaps.map((bitmap) => bitmap.closed)).toEqual([true, true]);
  });

  it("tras descartar no se puede preparar", async () => {
    const { preparer } = setup({ offscreen: false });
    const outcome = await preparer.open(FILE);
    if (outcome.kind !== "opened") throw new Error("no se abrió");
    outcome.photo.dispose();

    expect(await outcome.photo.prepare(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });

  it("cancelar mientras se descodifica cierra lo abierto y rechaza con el motivo", async () => {
    let release: (bitmap: FakeBitmap) => void = () => undefined;
    const late = new FakeBitmap(5152, 7728);
    const { preparer } = setup({
      offscreen: false,
      decode: () => new Promise<FakeBitmap>((resolve) => (release = resolve)),
    });
    const controller = new AbortController();
    const reason = new DOMException("cancelado", "AbortError");
    const assertion = expect(preparer.open(FILE, controller.signal)).rejects.toBe(reason);

    controller.abort(reason);
    release(late);
    await assertion;

    expect(late.closed).toBe(true);
  });
});
