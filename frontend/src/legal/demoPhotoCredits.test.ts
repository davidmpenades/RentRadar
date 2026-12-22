import { describe, expect, it } from "vitest";

import catalogSource from "../../../backend/apps/assets/demo_catalog.py?raw";
import credits from "./demoPhotoCredits.json";

// Los ficheros de foto que nombra el catálogo de producción
const catalogFiles = [...catalogSource.matchAll(/"([\w-]+\.jpg)"/g)].map((match) => match[1]);

// Cada licencia admitida, con el único dominio desde el que se enlazan sus fotos
const PAGES_BY_LICENSE: Record<string, RegExp> = {
  "Pexels License": /^https:\/\/www\.pexels\.com\/photo\/\d+\/$/,
  "Unsplash License": /^https:\/\/unsplash\.com\/photos\/[\w-]+$/,
  "Pixabay Content License": /^https:\/\/pixabay\.com\/(es\/)?photos\/[\w%-]+\/$/,
  "CC0 1.0": /^https:\/\/(commons\.wikimedia\.org\/(wiki\/File:|w\/index\.php\?curid=)|stocksnap\.io\/photo\/)\S+$/,
  "CC BY 2.0": /^https:\/\/commons\.wikimedia\.org\/wiki\/File:\S+$/,
  "Dominio público": /^https:\/\/commons\.wikimedia\.org\/wiki\/File:\S+$/,
};

// Las licencias que obligan a dar el título de la obra y el enlace a su texto
const LICENSE_TEXTS: Record<string, string> = {
  "CC BY 2.0": "https://creativecommons.org/licenses/by/2.0",
};

describe("demoPhotoCredits.json", () => {
  it("acredita veintisiete fotos", () => {
    expect(credits).toHaveLength(27);
  });

  it.each(credits)("$file: autor, licencia admitida y página de la foto en su dominio", (entry) => {
    expect(entry.author.trim()).not.toBe("");
    expect(Object.keys(PAGES_BY_LICENSE)).toContain(entry.license);
    expect(entry.page).toMatch(PAGES_BY_LICENSE[entry.license]!);
  });

  it.each(credits)("$file: título y enlace a la licencia solo si la licencia obliga", (entry) => {
    const licenseText = LICENSE_TEXTS[entry.license];
    const extra = licenseText ? ["licenseUrl", "title"] : [];
    expect(Object.keys(entry).sort()).toEqual(["author", "file", "license", "page", ...extra].sort());
    if (!("title" in entry)) return;
    expect(entry.title?.trim()).not.toBe("");
    expect(entry.licenseUrl).toBe(licenseText);
  });

  it("no admite licencias que ninguna foto use", () => {
    expect([...new Set(credits.map((entry) => entry.license))].sort()).toEqual(Object.keys(PAGES_BY_LICENSE).sort());
  });

  it("no repite ficheros ni páginas", () => {
    expect(new Set(credits.map((entry) => entry.file)).size).toBe(credits.length);
    expect(new Set(credits.map((entry) => entry.page)).size).toBe(credits.length);
  });

  // Rojo si: el catálogo nombra una foto sin crédito o deja un crédito sin foto
  it("acredita los mismos ficheros que el catálogo de producción", () => {
    expect(catalogFiles).toHaveLength(27);
    expect(credits.map((entry) => entry.file).sort()).toEqual([...catalogFiles].sort());
  });
});
