import { outputSize, renderTransform, sourceRect, type Frame, type Size, type Turns } from "./frame";

const JPEG_QUALITY = 0.92;
const JPEG_TYPE = "image/jpeg";
const WHITE = "#ffffff";

// Lo mínimo del contexto 2D que usa el recorte; el lienzo real (de pantalla o fuera de ella) lo cumple
export type DrawingContext<Image> = {
  fillStyle: string | CanvasGradient | CanvasPattern;
  imageSmoothingEnabled: boolean;
  imageSmoothingQuality: ImageSmoothingQuality;
  fillRect(x: number, y: number, width: number, height: number): void;
  setTransform(a: number, b: number, c: number, d: number, e: number, f: number): void;
  drawImage(
    image: Image,
    sx: number,
    sy: number,
    sw: number,
    sh: number,
    dx: number,
    dy: number,
    dw: number,
    dh: number,
  ): void;
};

export type OutputCanvas<Image> = {
  context: DrawingContext<Image>;
  toJpeg(quality: number): Promise<Blob | null>;
};

export type RenderPorts<Image> = {
  createCanvas(width: number, height: number): OutputCanvas<Image>;
};

export type RenderResult = { kind: "ready"; blob: Blob; width: number; height: number } | { kind: "cannotPrepare" };

// El navegador codifica un JPEG sobre negro si queda algo transparente, y el servidor aplana sobre blanco
export async function renderFrame<Image extends Size>(
  ports: RenderPorts<Image>,
  source: Image,
  frame: Frame,
  turns: Turns,
): Promise<RenderResult> {
  const output = outputSize(frame);
  const canvas = ports.createCanvas(output.width, output.height);
  const { context } = canvas;
  context.fillStyle = WHITE;
  context.fillRect(0, 0, output.width, output.height);
  context.imageSmoothingEnabled = true;
  context.imageSmoothingQuality = "high";

  // Se dibuja solo la parte del original que cae bajo el marco: la transformación gira y escala
  const bitmap = { width: source.width, height: source.height };
  context.setTransform(...renderTransform(frame, turns, bitmap, output.width));
  const area = sourceRect(frame, turns, bitmap);
  context.drawImage(source, area.x, area.y, area.width, area.height, area.x, area.y, area.width, area.height);

  const blob = await canvas.toJpeg(JPEG_QUALITY);
  // Un navegador sin codificador de JPEG puede devolver otro tipo sin avisar
  if (blob === null || blob.type !== JPEG_TYPE) return { kind: "cannotPrepare" };
  return { kind: "ready", blob, width: output.width, height: output.height };
}
