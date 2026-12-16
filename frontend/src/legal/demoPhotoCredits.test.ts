import { describe, expect, it } from "vitest";

import catalogSource from "../../../backend/apps/assets/demo_catalog.py?raw";
import demoSource from "../../../backend/apps/assets/demo.py?raw";
import credits from "./demoPhotoCredits.json";

// Los nombres de fichero de DEMO_PHOTOS, tal como están escritos en el comando
const demoFiles = [...(demoSource.match(/DEMO_PHOTOS = \(([\s\S]*?)\n\)/)?.[1] ?? "").matchAll(/"([\w-]+\.jpg)"/g)].map(
  (match) => match[1],
);

// Los ficheros de foto que nombra el catálogo de producción
const catalogFiles = [...catalogSource.matchAll(/"([\w-]+\.jpg)"/g)].map((match) => match[1]);

describe("demoPhotoCredits.json", () => {
  it("acredita seis fotos", () => {
    expect(credits).toHaveLength(6);
  });

  it.each(credits)("$file: autor, licencia de Pexels y página de la foto", (entry) => {
    expect(Object.keys(entry).sort()).toEqual(["author", "file", "license", "page"]);
    expect(entry.author.trim()).not.toBe("");
    expect(entry.license).toBe("Pexels License");
    expect(entry.page).toMatch(/^https:\/\/www\.pexels\.com\/photo\/\d+\/$/);
  });

  it("no repite ficheros ni páginas", () => {
    expect(new Set(credits.map((entry) => entry.file)).size).toBe(credits.length);
    expect(new Set(credits.map((entry) => entry.page)).size).toBe(credits.length);
  });

  // Rojo si: se cambia una foto de DEMO_PHOTOS y su crédito se queda con la anterior
  it("acredita los mismos ficheros que DEMO_PHOTOS", () => {
    expect(demoFiles).toHaveLength(6);
    expect(credits.map((entry) => entry.file).sort()).toEqual([...demoFiles].sort());
  });

  // Rojo si: el catálogo nombra una foto sin crédito o deja un crédito sin foto
  it("acredita los mismos ficheros que el catálogo de producción", () => {
    expect(catalogFiles).toHaveLength(6);
    expect(credits.map((entry) => entry.file).sort()).toEqual([...catalogFiles].sort());
  });
});
