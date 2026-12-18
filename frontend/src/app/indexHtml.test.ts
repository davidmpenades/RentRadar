import { describe, expect, it } from "vitest";
import html from "../../index.html?raw";

// Un atributo sin valor (crossorigin) sale con la cadena vacía
function tagsOf(name: string): Record<string, string>[] {
  return [...html.matchAll(new RegExp(`<${name}\\b[^>]*>`, "g"))].map(([tag]) =>
    Object.fromEntries([...tag.matchAll(/\s([\w-]+)(?:="([^"]*)")?/g)].map((match): [string, string] => [match[1]!, match[2] ?? ""])),
  );
}

const links = (rel: string) => tagsOf("link").filter((attributes) => attributes.rel === rel);
const metas = (name: string) => tagsOf("meta").filter((attributes) => attributes.name === name);
const properties = (property: string) => tagsOf("meta").filter((attributes) => attributes.property === property);

const DESCRIPTION =
  "Demostración de RentRadar: busca un municipio de España y mira en el mapa bienes de ejemplo en alquiler entre particulares y profesionales.";

describe("index.html", () => {
  it("declara el icono del sitio: el SVG de public/, una sola vez", () => {
    expect(links("icon")).toEqual([{ rel: "icon", href: "/icon.svg", type: "image/svg+xml" }]);
  });

  it("ya no declara el icono vacío", () => {
    expect(html).not.toContain("data:,");
  });

  it("declara el color de tema del navegador: el de la barra, azul noche", () => {
    expect(metas("theme-color")).toEqual([{ name: "theme-color", content: "#0A1020" }]);
  });

  it("declara el esquema de color oscuro, porque la interfaz es oscura y no hay modo claro", () => {
    expect(metas("color-scheme")).toEqual([{ name: "color-scheme", content: "dark" }]);
  });

  it("declara la descripción de la página, de 70 a 160 caracteres", () => {
    expect(metas("description")).toEqual([{ name: "description", content: DESCRIPTION }]);
    const length = [...DESCRIPTION].length;
    expect(length).toBeGreaterThanOrEqual(70);
    expect(length).toBeLessThanOrEqual(160);
  });

  it("declara las etiquetas Open Graph del sitio, con el dominio real, y ninguna más", () => {
    const declared = tagsOf("meta")
      .filter((attributes) => attributes.property?.startsWith("og:"))
      .map(({ property, content }) => [property, content]);
    expect(declared).toEqual([
      ["og:title", "RentRadar"],
      ["og:description", DESCRIPTION],
      ["og:type", "website"],
      ["og:locale", "es_ES"],
      ["og:site_name", "RentRadar"],
      ["og:url", "https://rentradar.es/"],
      ["og:image", "https://rentradar.es/og-image.jpg"],
      ["og:image:width", "640"],
      ["og:image:height", "640"],
    ]);
    expect(properties("og:title")[0]?.content).toBe(/<title>([^<]*)<\/title>/.exec(html)?.[1]);
  });

  it("no declara ninguna preconexión", () => {
    expect(links("preconnect")).toEqual([]);
  });

  it("sin recursos de terceros: ningún enlace, script ni imagen apunta fuera del origen", () => {
    const external = ["link", "script", "img", "source", "iframe", "meta"]
      .flatMap(tagsOf)
      .flatMap((attributes) => [attributes.href, attributes.src])
      .filter((url) => url !== undefined && /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(url) && !url.startsWith("data:"));
    expect(external).toEqual([]);
  });
});
