import { describe, expect, it } from "vitest";

import { type Chunk, readChunks, readImageHeader } from "../testing/webp";

const FOLDER = "../assets/cover/";
// Sin eager: solo se listan los nombres de todo lo que haya en la carpeta
const folder = import.meta.glob("../assets/cover/**/*", { query: "?url", exhaustive: true });
const names = Object.keys(folder)
  .map((path) => path.slice(FOLDER.length))
  .sort();

const images = import.meta.glob<string>("../assets/cover/*.webp", {
  eager: true,
  query: "?inline",
  import: "default",
});
const DATA_URI_PREFIX = "data:image/webp;base64,";
const bytesOf = (dataUri: string) =>
  Uint8Array.from(atob(dataUri.slice(DATA_URI_PREFIX.length)), (char) => char.charCodeAt(0));

// Solo los bloques de imagen: EXIF, XMP e ICCP quedan fuera
const IMAGE_CHUNKS = new Set(["VP8 ", "VP8L", "VP8X", "ALPH"]);
const VP8X_ALPHA_FLAG = 0x10;
const EXPECTED = [
  { file: "kayak-1600.webp", width: 1600, height: 1200, alpha: false },
  { file: "kayak-960.webp", width: 960, height: 720, alpha: false },
  { file: "pin.webp", width: 480, height: 453, alpha: true },
];

function hasAlpha(view: DataView, chunks: Chunk[]): boolean {
  const [first] = chunks;
  if (first?.id === "VP8X") {
    const flagged = (view.getUint8(first.payload) & VP8X_ALPHA_FLAG) !== 0;
    return flagged && chunks.some((chunk) => chunk.id === "ALPH" || chunk.id === "VP8L");
  }
  const lossless = chunks.find((chunk) => chunk.id === "VP8L");
  return lossless !== undefined && readImageHeader(view, lossless)?.alphaIndicator === true;
}

describe("la carpeta de las imágenes de la portada", () => {
  it("tiene las imágenes esperadas y la procedencia, y nada más", () => {
    expect(names).toEqual(["README.md", ...EXPECTED.map((entry) => entry.file)].sort());
  });

  it.each(EXPECTED)("$file mide $width × $height y no lleva EXIF, XMP ni perfil de color", (entry) => {
    const dataUri = images[`${FOLDER}${entry.file}`];
    expect(dataUri?.startsWith(DATA_URI_PREFIX)).toBe(true);
    const bytes = bytesOf(dataUri ?? "");
    const view = new DataView(bytes.buffer);
    const chunks = readChunks(view);
    expect(chunks).not.toBeNull();
    expect((chunks ?? []).filter((chunk) => !IMAGE_CHUNKS.has(chunk.id))).toEqual([]);
    const image = (chunks ?? []).find((chunk) => chunk.id === "VP8 " || chunk.id === "VP8L");
    expect(image).toBeDefined();
    const header = image === undefined ? null : readImageHeader(view, image);
    expect(header).toMatchObject({ width: entry.width, height: entry.height });
    expect(hasAlpha(view, chunks ?? [])).toBe(entry.alpha);
  });
});
