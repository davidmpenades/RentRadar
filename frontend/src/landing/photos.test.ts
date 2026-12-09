import { describe, expect, it } from "vitest";

import credits from "../assets/landing/credits.json";
import { CATEGORY_KEYS } from "../testing/categoryKeys";
import { readChunks, readImageHeader } from "../testing/webp";

const FOLDER = "../assets/landing/";
// Sin eager: solo se listan los nombres de todo lo que haya en la carpeta
const folder = import.meta.glob("../assets/landing/**/*", { query: "?url", exhaustive: true });
const names = Object.keys(folder)
  .map((path) => path.slice(FOLDER.length))
  .sort();

const images = import.meta.glob<string>("../assets/landing/*.webp", {
  eager: true,
  query: "?inline",
  import: "default",
});
const DATA_URI_PREFIX = "data:image/webp;base64,";
const bytesOf = (dataUri: string) =>
  Uint8Array.from(atob(dataUri.slice(DATA_URI_PREFIX.length)), (char) => char.charCodeAt(0));
const fileOf = (path: string) => path.slice(path.lastIndexOf("/") + 1);

const EXPECTED_PHOTOS = 8;
const PHOTO_SIZE = 640;
// Solo los bloques de imagen: EXIF, XMP e ICCP quedan fuera
const IMAGE_CHUNKS = new Set(["VP8 ", "VP8L", "VP8X", "ALPH"]);
const SOURCES = [
  { license: "Unsplash License", pagePrefix: "https://unsplash.com/photos/" },
  { license: "Pexels License", pagePrefix: "https://www.pexels.com/photo/" },
];

describe("la carpeta de las fotos del collage", () => {
  it("tiene las 8 fotos y la anotación, y nada más", () => {
    const expected = ["credits.json", ...credits.map((entry) => entry.file)].sort();
    expect(credits).toHaveLength(EXPECTED_PHOTOS);
    expect(names).toEqual(expected);
  });

  it.each(Object.entries(images))("%s es un WebP de 640 × 640 sin EXIF, XMP ni perfil de color", (_path, dataUri) => {
    expect(dataUri.startsWith(DATA_URI_PREFIX)).toBe(true);
    const bytes = bytesOf(dataUri);
    const view = new DataView(bytes.buffer);
    const chunks = readChunks(view);
    expect(chunks).not.toBeNull();
    expect((chunks ?? []).filter((chunk) => !IMAGE_CHUNKS.has(chunk.id))).toEqual([]);
    const image = (chunks ?? []).find((chunk) => chunk.id === "VP8 " || chunk.id === "VP8L");
    expect(image).toBeDefined();
    const header = image === undefined ? null : readImageHeader(view, image);
    expect(header).toMatchObject({ width: PHOTO_SIZE, height: PHOTO_SIZE });
  });
});

describe("credits.json", () => {
  it.each(credits)("$file: autor, página, licencia y categoría", (entry) => {
    expect(Object.keys(images).map(fileOf)).toContain(entry.file);
    expect(entry.file).toBe(`${entry.category}.webp`);
    expect(CATEGORY_KEYS as readonly string[]).toContain(entry.category);
    expect(entry.author.trim()).not.toBe("");
    const source = SOURCES.find((one) => one.license === entry.license);
    expect(source).toBeDefined();
    expect(entry.page.startsWith(source?.pagePrefix ?? "\0")).toBe(true);
  });

  it("no repite foto ni categoría", () => {
    expect(new Set(credits.map((entry) => entry.file)).size).toBe(credits.length);
    expect(new Set(credits.map((entry) => entry.category)).size).toBe(credits.length);
  });

  it("anota solo la modificación de la canoa", () => {
    const modified = credits.filter((entry) => "modified" in entry).map((entry) => entry.file);
    expect(modified).toEqual(["canoe.webp"]);
  });
});
