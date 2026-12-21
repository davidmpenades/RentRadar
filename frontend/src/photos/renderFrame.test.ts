import { describe, expect, it } from "vitest";

import { initialFrame, outputSize, renderTransform, sourceRect, type Turns } from "./frame";
import { renderFrame, type DrawingContext, type OutputCanvas, type RenderPorts } from "./renderFrame";

type Image = { width: number; height: number };
type Call = { name: string; args: number[]; fillStyle: string; image?: Image };

const SOURCE: Image = { width: 5152, height: 7728 };

function jpeg(): Blob {
  return new Blob(["jpeg"], { type: "image/jpeg" });
}

// Un lienzo de mentira que anota cada operación con el color de relleno vigente
function setup(encode: (quality: number) => Promise<Blob | null> = () => Promise.resolve(jpeg())) {
  const calls: Call[] = [];
  const created: { width: number; height: number }[] = [];
  const qualities: number[] = [];
  let fillStyle = "";
  const context: DrawingContext<Image> = {
    get fillStyle() {
      return fillStyle;
    },
    set fillStyle(value) {
      fillStyle = String(value);
    },
    imageSmoothingEnabled: false,
    imageSmoothingQuality: "low",
    fillRect: (...args) => calls.push({ name: "fillRect", args, fillStyle }),
    setTransform: (...args) => calls.push({ name: "setTransform", args, fillStyle }),
    drawImage: (image, ...args) => calls.push({ name: "drawImage", args, fillStyle, image }),
  };
  const canvas: OutputCanvas<Image> = {
    context,
    toJpeg: (quality) => {
      qualities.push(quality);
      return encode(quality);
    },
  };
  const ports: RenderPorts<Image> = {
    createCanvas: (width, height) => {
      created.push({ width, height });
      return canvas;
    },
  };
  return { ports, calls, created, qualities, context };
}

describe("renderFrame", () => {
  it("crea el lienzo con el tamaño de salida del marco", async () => {
    const { ports, created } = setup();
    const frame = initialFrame(SOURCE);

    await renderFrame(ports, SOURCE, frame, 0);

    expect(created).toEqual([outputSize(frame)]);
  });

  it("pinta un fondo blanco entero antes de dibujar la foto", async () => {
    const { ports, calls } = setup();
    const frame = initialFrame(SOURCE);
    const output = outputSize(frame);

    await renderFrame(ports, SOURCE, frame, 0);

    const names = calls.map((call) => call.name);
    expect(names.indexOf("fillRect")).toBeGreaterThanOrEqual(0);
    expect(names.indexOf("fillRect")).toBeLessThan(names.indexOf("drawImage"));
    const fill = calls.find((call) => call.name === "fillRect");
    expect(fill?.args).toEqual([0, 0, output.width, output.height]);
    expect(fill?.fillStyle.toLowerCase()).toMatch(/^(#fff|#ffffff|white)$/);
  });

  it("dibuja con drawImage de 9 argumentos sobre el recorte de origen, no sobre la imagen entera", async () => {
    const { ports, calls } = setup();
    const frame = initialFrame(SOURCE);

    await renderFrame(ports, SOURCE, frame, 0);

    const draws = calls.filter((call) => call.name === "drawImage");
    expect(draws).toHaveLength(1);
    const draw = draws[0]!;
    // El primer argumento es la imagen; los otros ocho, el origen y el destino
    expect(draw.image).toBe(SOURCE);
    expect(draw.args).toHaveLength(8);
    const source = sourceRect(frame, 0, SOURCE);
    expect(draw.args.slice(0, 4)).toEqual([source.x, source.y, source.width, source.height]);
  });

  it.each([0, 1, 2, 3] as Turns[])("aplica la transformación de %i cuartos de vuelta antes de dibujar", async (turns) => {
    const { ports, calls } = setup();
    const shown = turns % 2 ? { width: SOURCE.height, height: SOURCE.width } : SOURCE;
    const frame = initialFrame(shown);

    await renderFrame(ports, SOURCE, frame, turns);

    const transform = calls.find((call) => call.name === "setTransform");
    expect(transform?.args).toEqual([...renderTransform(frame, turns, SOURCE, outputSize(frame).width)]);
    expect(calls.findIndex((call) => call.name === "setTransform")).toBeLessThan(
      calls.findIndex((call) => call.name === "drawImage"),
    );
  });

  it("pide el JPEG con calidad 0,92", async () => {
    const { ports, qualities } = setup();

    await renderFrame(ports, SOURCE, initialFrame(SOURCE), 0);

    expect(qualities).toEqual([0.92]);
  });

  it("devuelve el JPEG con el tamaño de salida", async () => {
    const { ports } = setup();
    const frame = initialFrame(SOURCE);

    const result = await renderFrame(ports, SOURCE, frame, 0);

    expect(result).toMatchObject({ kind: "ready", width: outputSize(frame).width, height: outputSize(frame).height });
    if (result.kind === "ready") expect(result.blob.type).toBe("image/jpeg");
  });

  it("suaviza con la mejor calidad al reducir", async () => {
    const { ports, context } = setup();

    await renderFrame(ports, SOURCE, initialFrame(SOURCE), 0);

    expect(context.imageSmoothingEnabled).toBe(true);
    expect(context.imageSmoothingQuality).toBe("high");
  });

  it("un blob nulo no se puede preparar", async () => {
    const { ports } = setup(() => Promise.resolve(null));

    expect(await renderFrame(ports, SOURCE, initialFrame(SOURCE), 0)).toEqual({ kind: "cannotPrepare" });
  });

  it.each(["image/png", "image/webp", ""])(
    "un blob de tipo «%s» no se puede preparar: el navegador no codificó JPEG",
    async (type) => {
      const { ports } = setup(() => Promise.resolve(new Blob(["x"], { type })));

      expect(await renderFrame(ports, SOURCE, initialFrame(SOURCE), 0)).toEqual({ kind: "cannotPrepare" });
    },
  );

  it("un error del lienzo al codificar se propaga: no se inventa un resultado", async () => {
    const { ports } = setup(() => Promise.reject(new Error("sin memoria")));

    await expect(renderFrame(ports, SOURCE, initialFrame(SOURCE), 0)).rejects.toThrow("sin memoria");
  });
});
