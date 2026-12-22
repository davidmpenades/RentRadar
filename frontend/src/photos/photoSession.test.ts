import { describe, expect, it } from "vitest";

import type { RenderPorts } from "./renderFrame";
import { answerPrepareRequest, createPhotoSession, workingSize, type SessionPorts } from "./photoSession";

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

function setup(
  options: {
    decode?: (file: Blob) => Promise<FakeBitmap>;
    shrink?: (bitmap: FakeBitmap, size: { width: number; height: number }) => Promise<FakeBitmap>;
    encode?: () => Promise<Blob | null>;
  } = {},
) {
  const bitmaps: FakeBitmap[] = [];
  const created = (width: number, height: number) => {
    const bitmap = new FakeBitmap(width, height);
    bitmaps.push(bitmap);
    return bitmap;
  };
  const shrinks: { width: number; height: number }[] = [];
  const decoded: Blob[] = [];
  const render: RenderPorts<FakeBitmap> = {
    createCanvas: () => ({
      context: {
        fillStyle: "",
        imageSmoothingEnabled: false,
        imageSmoothingQuality: "low",
        fillRect: () => undefined,
        setTransform: () => undefined,
        drawImage: () => undefined,
      },
      toJpeg: options.encode ?? (() => Promise.resolve(new Blob(["jpeg"], { type: "image/jpeg" }))),
    }),
  };
  const ports: SessionPorts<FakeBitmap> = {
    decode:
      options.decode ??
      ((file) => {
        decoded.push(file);
        return Promise.resolve(created(5152, 7728));
      }),
    shrink:
      options.shrink ??
      ((_bitmap, size) => {
        shrinks.push(size);
        return Promise.resolve(created(size.width, size.height));
      }),
    render,
  };
  return { session: createPhotoSession(ports), bitmaps, shrinks, decoded };
}

describe("workingSize", () => {
  it("reduce a 2560 px de lado largo conservando la proporción", () => {
    expect(workingSize({ width: 5152, height: 7728 })).toEqual({ width: 1707, height: 2560 });
    expect(workingSize({ width: 7728, height: 5152 })).toEqual({ width: 2560, height: 1707 });
  });

  it("no agranda una imagen que ya cabe", () => {
    expect(workingSize({ width: 1600, height: 1200 })).toEqual({ width: 1600, height: 1200 });
    expect(workingSize({ width: 2560, height: 2000 })).toEqual({ width: 2560, height: 2000 });
  });

  it("nunca baja de un píxel por lado", () => {
    expect(workingSize({ width: 20_000, height: 1 })).toEqual({ width: 2560, height: 1 });
  });
});

describe("abrir", () => {
  it("descodifica el fichero y devuelve su tamaño y una copia de trabajo reducida", async () => {
    const { session, decoded, shrinks } = setup();

    const outcome = await session.open(FILE);

    expect(decoded).toEqual([FILE]);
    expect(shrinks).toEqual([{ width: 1707, height: 2560 }]);
    expect(outcome).toMatchObject({ kind: "opened", size: { width: 5152, height: 7728 } });
    if (outcome.kind === "opened") expect(outcome.working).toMatchObject({ width: 1707, height: 2560 });
  });

  it("conserva el original abierto para preparar después", async () => {
    const { session, bitmaps } = setup();

    await session.open(FILE);

    expect(bitmaps[0]?.closed).toBe(false);
  });

  it("un fichero que el navegador no descodifica es ilegible", async () => {
    const { session, bitmaps } = setup({ decode: () => Promise.reject(new DOMException("x", "InvalidStateError")) });

    expect(await session.open(FILE)).toEqual({ kind: "failed", reason: "unreadable" });
    expect(bitmaps).toHaveLength(0);
  });

  it("si falla la copia reducida cierra el original", async () => {
    const { session, bitmaps } = setup({ shrink: () => Promise.reject(new RangeError("memoria")) });

    expect(await session.open(FILE)).toEqual({ kind: "failed", reason: "unreadable" });
    expect(bitmaps).toHaveLength(1);
    expect(bitmaps[0]?.closed).toBe(true);
  });

  it("una imagen sin píxeles es ilegible y se cierra", async () => {
    const empty = new FakeBitmap(0, 100);
    const { session } = setup({ decode: () => Promise.resolve(empty) });

    expect(await session.open(FILE)).toEqual({ kind: "failed", reason: "unreadable" });
    expect(empty.closed).toBe(true);
  });

  it("abrir otra vez cierra el original anterior", async () => {
    const { session, bitmaps } = setup();

    await session.open(FILE);
    await session.open(FILE);

    expect(bitmaps[0]?.closed).toBe(true);
    expect(bitmaps[2]?.closed).toBe(false);
  });

  it("cerrar libera el original", async () => {
    const { session, bitmaps } = setup();
    await session.open(FILE);

    session.close();
    session.close();

    expect(bitmaps[0]?.closed).toBe(true);
  });
});

describe("preparar", () => {
  it("devuelve el JPEG con el tamaño de salida", async () => {
    const { session } = setup();
    await session.open(FILE);

    const outcome = await session.render(FRAME, 0);

    expect(outcome).toMatchObject({ kind: "rendered", width: 1600, height: 1200 });
    if (outcome.kind === "rendered") expect(outcome.blob.type).toBe("image/jpeg");
  });

  it("sin foto abierta no se puede preparar", async () => {
    const { session } = setup();

    expect(await session.render(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });

  it("tras cerrar no se puede preparar", async () => {
    const { session } = setup();
    await session.open(FILE);
    session.close();

    expect(await session.render(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });

  it.each([
    ["que no es 4:3", { x: 0, y: 0, width: 800, height: 601 }],
    ["de menos de 400 × 300", { x: 0, y: 0, width: 396, height: 297 }],
    ["que se sale de la imagen", { x: 1000, y: 0, width: 5152, height: 3864 }],
  ])("un marco %s no se dibuja", async (_name, frame) => {
    let drawn = false;
    const { session } = setup({
      encode: () => {
        drawn = true;
        return Promise.resolve(new Blob(["x"], { type: "image/jpeg" }));
      },
    });
    await session.open(FILE);

    expect(await session.render(frame, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
    expect(drawn).toBe(false);
  });

  it("valida el marco contra la imagen girada", async () => {
    const { session } = setup();
    await session.open(FILE);
    // Con un cuarto de vuelta la imagen es de 7728 × 5152: este marco de 7728 de ancho cabe y el del giro 0 no
    const wide = { x: 0, y: 0, width: 7728, height: 5796 };

    expect(await session.render(wide, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
    expect(await session.render({ x: 0, y: 0, width: 5152, height: 3864 }, 1)).toMatchObject({ kind: "rendered" });
  });

  it("un JPEG que el navegador no pudo codificar no se puede preparar", async () => {
    const { session } = setup({ encode: () => Promise.resolve(new Blob(["x"], { type: "image/png" })) });
    await session.open(FILE);

    expect(await session.render(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });

  it("un fallo del lienzo al codificar no se puede preparar", async () => {
    const { session } = setup({ encode: () => Promise.reject(new Error("sin memoria")) });
    await session.open(FILE);

    expect(await session.render(FRAME, 0)).toEqual({ kind: "failed", reason: "cannotPrepare" });
  });
});

describe("answerPrepareRequest", () => {
  it("abre y devuelve el tamaño con la imagen de trabajo", async () => {
    const { session } = setup();

    const response = await answerPrepareRequest(session, { type: "open", file: FILE });

    expect(response).toMatchObject({ type: "opened", size: { width: 5152, height: 7728 } });
  });

  it("prepara y devuelve el JPEG", async () => {
    const { session } = setup();
    await answerPrepareRequest(session, { type: "open", file: FILE });

    const response = await answerPrepareRequest(session, { type: "render", frame: FRAME, turns: 0 });

    expect(response).toMatchObject({ type: "rendered", width: 1600, height: 1200 });
  });

  it("un fichero ilegible responde con el fallo", async () => {
    const { session } = setup({ decode: () => Promise.reject(new Error("x")) });

    expect(await answerPrepareRequest(session, { type: "open", file: FILE })).toEqual({
      type: "failed",
      reason: "unreadable",
    });
  });

  it.each([undefined, "hola", { type: "open" }, { type: "render", frame: FRAME }])(
    "un mensaje que no es del protocolo (%j) responde con un fallo y no hace nada",
    async (data) => {
      const { session, decoded } = setup();

      expect(await answerPrepareRequest(session, data)).toEqual({ type: "failed", reason: "cannotPrepare" });
      expect(decoded).toHaveLength(0);
    },
  );
});
