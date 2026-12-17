import { describe, expect, it } from "vitest";
import html from "../../index.html?raw";

// No hay tipos de Node en el frontend: el módulo se importa por un especificador en variable
const FS_MODULE = "node:fs";
const { readFileSync } = (await import(/* @vite-ignore */ FS_MODULE)) as { readFileSync: (path: URL) => Uint8Array };

const publicFile = (name: string) => readFileSync(new URL(`../../public/${name}`, import.meta.url));
const textOfFile = (name: string) => new TextDecoder().decode(publicFile(name));
const exists = (name: string) => {
  try {
    publicFile(name);
    return true;
  } catch {
    return false;
  }
};

// Ancho y alto de un JPEG: están en el primer marcador de cuadro (SOF)
function jpegSize(bytes: Uint8Array): { width: number; height: number } | null {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let offset = 2;
  while (offset + 9 < bytes.length) {
    if (bytes[offset] !== 0xff) return null;
    const marker = bytes[offset + 1]!;
    const isFrame = marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker);
    if (isFrame) return { height: view.getUint16(offset + 5), width: view.getUint16(offset + 7) };
    offset += 2 + view.getUint16(offset + 2);
  }
  return null;
}

const property = (name: string) =>
  [...html.matchAll(/<meta\s+property="([^"]+)"\s+content="([^"]*)"/g)].find((match) => match[1] === name)?.[2];

describe("metadatos del sitio", () => {
  it("la dirección y la imagen de Open Graph son absolutas y del dominio real", () => {
    expect(property("og:url")).toBe("https://rentradar.es/");
    expect(property("og:image")).toBe("https://rentradar.es/og-image.jpg");
  });

  it("la imagen existe en public/, es un JPEG y mide lo que dice, sin ampliarla", () => {
    const bytes = publicFile("og-image.jpg");
    expect([bytes[0], bytes[1]]).toEqual([0xff, 0xd8]);
    const size = jpegSize(bytes);
    expect(size).toEqual({ width: Number(property("og:image:width")), height: Number(property("og:image:height")) });
    // La foto de origen de la portada mide 640 px: no se amplía
    expect(size!.width).toBeLessThanOrEqual(640);
  });

  it("robots.txt veta todo el sitio, porque la demostración no se indexa", () => {
    expect(textOfFile("robots.txt")).toBe("User-agent: *\nDisallow: /\n");
  });

  it("no hay mapa del sitio: ni fichero ni referencia", () => {
    expect(exists("sitemap.xml")).toBe(false);
    expect(textOfFile("robots.txt").toLowerCase()).not.toContain("sitemap");
  });

  it("no anticipa ninguna conexión al servidor de teselas", () => {
    expect(html).not.toMatch(/rel="(?:preconnect|dns-prefetch|preload|prefetch)"/);
    expect(html.toLowerCase()).not.toContain("openfreemap");
  });
});
