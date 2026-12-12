import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { AssetDetail } from "../api/assetDetail";
import { classesOf } from "../testing/classesOf";
import { AssetDetailView } from "./AssetDetailView";
import type { ContactPresentation } from "./contact";
import type { DetailView } from "./detailState";

const NBSP = String.fromCharCode(160);
const noop = () => {};
const ASSET_ID = "87508ffc-8a25-4c3f-8bb2-fecb7bab8957";

const DETAIL: AssetDetail = {
  title: "Piscina con zona de césped",
  category_slug: "pool",
  category_name: "Piscina",
  description: "Piscina de ocho por cuatro.\nCon zona de césped.",
  price: "25.50",
  currency: "EUR",
  price_unit: "hour",
  privacy_radius: 2000,
  photos: [],
};

const escape = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const HOSTILE = ["<img src=x onerror=alert(1)>", "<script>alert(1)</script>", '"><svg onload=alert(1)>', "&lt;b&gt;"];

const IDLE: ContactPresentation = { ariaDisabled: false, message: "", canRetry: false };

function render(view: DetailView, contact: ContactPresentation = IDLE): string {
  return renderToStaticMarkup(
    createElement(AssetDetailView, {
      assetId: ASSET_ID,
      view,
      contact,
      onClose: noop,
      onRetry: noop,
      onContact: noop,
      onRetryContact: noop,
    }),
  );
}
const loaded = (overrides: Partial<AssetDetail> = {}, contact: ContactPresentation = IDLE): string =>
  render({ kind: "loaded", detail: { ...DETAIL, ...overrides } }, contact);
const tagOf = (html: string, tag: string) => html.match(new RegExp(`<${tag}\\b[^>]*>`))?.[0] ?? "";

describe("AssetDetailView: el contenedor", () => {
  it("es una sección con nombre, que recibe el foco por código y cubre la zona", () => {
    const section = tagOf(loaded(), "section");
    expect(section).toContain('aria-label="Ficha del bien"');
    expect(section).toContain('tabindex="-1"');
    expect(classesOf(section)).toEqual(
      expect.arrayContaining(["absolute", "inset-0", "overflow-y-auto", "bg-sky", "z-[18]", "outline-none!"]),
    );
  });

  it("el botón de cierre es un botón de 44 px con nombre accesible", () => {
    const html = loaded();
    const button = html.match(/<button\b[^>]*aria-label="Cerrar la ficha"[^>]*>/)?.[0] ?? "";
    expect(button).toContain('type="button"');
    expect(classesOf(button)).toEqual(expect.arrayContaining(["btn", "btn-secondary", "size-11"]));
    expect(html).toMatch(/<svg\b[^>]*aria-hidden="true"/);
  });

  it("siempre lleva una región de estado que anuncia con cortesía", () => {
    for (const view of [
      { kind: "loading" },
      { kind: "notFound" },
      { kind: "error", failure: "network" },
      { kind: "loaded", detail: DETAIL },
    ] satisfies DetailView[]) {
      const status = render(view).match(/<div\b[^>]*role="status"[^>]*>/)?.[0] ?? "";
      expect(status).toContain('aria-live="polite"');
      expect(status).toContain('tabindex="-1"');
    }
  });
});

describe("AssetDetailView: la ficha cargada", () => {
  it("enseña título, categoría, precio con unidad y zona aproximada", () => {
    const html = loaded().replaceAll(NBSP, " ");
    expect(html).toContain("Piscina con zona de césped");
    expect(html).toContain("Piscina");
    expect(html).toContain("25,50 €");
    expect(html).toContain("hora");
    expect(html).toContain("Zona aproximada de unos 2 km. La ubicación exacta no se publica.");
  });

  it("une el importe, la barra y la unidad con espacios duros, como la tarjeta", () => {
    expect(loaded()).toContain(`</span>${NBSP}/${NBSP}hora`);
  });

  it("el título es un h2 con <bdi> y se parte en cualquier punto", () => {
    const html = loaded();
    expect(html).toMatch(/<h2\b[^>]*wrap-anywhere[^>]*><bdi>Piscina con zona de césped<\/bdi><\/h2>/);
  });

  it("la descripción conserva los saltos de línea y se parte en cualquier punto", () => {
    const paragraph = loaded().match(/<p\b[^>]*whitespace-pre-wrap[^>]*>[\s\S]*?<\/p>/)?.[0] ?? "";
    expect(classesOf(paragraph)).toEqual(expect.arrayContaining(["whitespace-pre-wrap", "wrap-anywhere"]));
    expect(paragraph).toContain("Piscina de ocho por cuatro.\nCon zona de césped.");
  });

  it.each(HOSTILE)("una descripción con marcado (%s) sale escapada, como texto", (description) => {
    const html = loaded({ description });
    expect(html).toContain(escape(description));
    expect(html).not.toContain("<img src=x");
    expect(html).not.toContain("<script");
    expect(html).not.toContain("<svg onload");
  });

  it.each(HOSTILE)("un título (%s) y una categoría hostiles salen escapados", (value) => {
    const html = loaded({ title: value, category_name: value });
    expect(html).toContain(escape(value));
    expect(html).not.toContain("<img src=x");
    expect(html).not.toContain("<script");
  });

  it("sin fotos, enseña la imagen de la categoría en una caja 4:3, decorativa", () => {
    const html = loaded();
    const box = html.match(/<div class="[^"]*aspect-\[4\/3\][^"]*"/)?.[0] ?? "";
    expect(classesOf(box)).toEqual(expect.arrayContaining(["aspect-[4/3]", "bg-white"]));
    const images = html.match(/<img\b[^>]*>/g) ?? [];
    expect(images.length).toBeGreaterThanOrEqual(1);
    for (const image of images) expect(image).toContain('alt=""');
    expect(images.some((image) => classesOf(image).includes("object-scale-down"))).toBe(true);
  });

  it("sin fotos no hay carrusel; con fotos sí, y la caja de la categoría no aparece", () => {
    expect(loaded()).not.toContain('aria-roledescription="carrusel"');
    const photos = [{ public_id: "4cd546e8-bde9-47e5-afc7-1d11b148c701", width: 1600, height: 1200 }];
    const html = loaded({ photos });
    expect(html).toContain('aria-roledescription="carrusel"');
    expect(html).toContain(`/api/v1/public/assets/${ASSET_ID}/photos/${photos[0]!.public_id}/large/`);
    expect(html).not.toContain("object-scale-down");
  });

  it("no ofrece «Reintentar» ni «Volver al mapa» con la ficha cargada", () => {
    expect(loaded()).not.toContain("Reintentar");
    expect(loaded()).not.toContain("Volver al mapa");
  });

  it("no lleva ningún enlace ni coordenadas", () => {
    const html = loaded();
    expect(html).not.toMatch(/<a\b/);
    expect(html).not.toMatch(/latitude|longitude|coordinates/i);
  });
});

describe("AssetDetailView: los demás estados", () => {
  it("cargando, anuncia «Cargando el bien…» y no pinta título ni columnas", () => {
    const html = render({ kind: "loading" });
    expect(html).toContain("Cargando el bien…");
    expect(html).not.toMatch(/<h2\b/);
    expect(html).not.toContain("min-[640px]:grid-cols-2");
    expect(html).not.toMatch(/<button\b[^>]*>\s*(Reintentar|Volver al mapa)/);
  });

  it("no disponible, dice que no lo está y ofrece «Volver al mapa» como botón principal, sin «Reintentar»", () => {
    const html = render({ kind: "notFound" });
    expect(html).toContain("Este bien no está disponible.");
    const button = html.match(/<button\b[^>]*btn-primary[^>]*>[^<]*Volver al mapa/)?.[0] ?? "";
    expect(button).not.toBe("");
    expect(html).not.toContain("Reintentar");
    expect(html).not.toMatch(/<h2\b/);
  });

  it.each([
    ["network", "No hay conexión. Comprueba tu red y vuelve a intentarlo."],
    ["timeout", "El servidor tarda demasiado en responder."],
    ["server", "Ha habido un problema en el servidor."],
    ["throttled", "Demasiadas peticiones seguidas. Espera un momento y vuelve a intentarlo."],
    ["invalid", "No se ha podido leer el bien."],
    ["unexpected", "Ha ocurrido un error inesperado. Vuelve a intentarlo."],
  ] as const)("con el error %s dice su mensaje y ofrece «Reintentar» como botón principal", (failure, text) => {
    const html = render({ kind: "error", failure });
    expect(html).toContain(text);
    expect(html).toMatch(/<button\b[^>]*btn-primary[^>]*>Reintentar<\/button>/);
    expect(html).not.toContain("Volver al mapa");
    expect(html).not.toMatch(/<h2\b/);
  });

  it("el mensaje de error no lleva datos técnicos", () => {
    const html = render({ kind: "error", failure: "server" });
    expect(html).not.toMatch(/\b(404|500|429|HTTP|fetch|undefined|Error)\b/);
  });

  it("el cierre sigue disponible en todos los estados", () => {
    for (const view of [
      { kind: "loading" },
      { kind: "notFound" },
      { kind: "error", failure: "network" },
    ] satisfies DetailView[]) {
      expect(render(view)).toContain('aria-label="Cerrar la ficha"');
    }
  });
});

describe("AssetDetailView: Contactar", () => {
  const contactButton = (html: string) => html.match(/<button\b[^>]*>Contactar<\/button>/)?.[0] ?? "";

  it("es un botón principal de 44 px bajo el precio", () => {
    const html = loaded();
    const button = contactButton(html);
    expect(button).toContain('type="button"');
    expect(classesOf(button)).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
    expect(html.indexOf("hora")).toBeLessThan(html.indexOf("Contactar"));
    expect(html.indexOf("Contactar")).toBeLessThan(html.indexOf("Zona aproximada"));
  });

  it("solo existe con la ficha cargada", () => {
    for (const view of [
      { kind: "loading" },
      { kind: "notFound" },
      { kind: "error", failure: "network" },
    ] satisfies DetailView[]) {
      expect(render(view)).not.toContain("Contactar");
    }
  });

  it("activo lleva aria-disabled falso; por comprobar o enviando, verdadero", () => {
    expect(contactButton(loaded())).toContain('aria-disabled="false"');
    expect(contactButton(loaded({}, { ...IDLE, ariaDisabled: true }))).toContain('aria-disabled="true"');
  });

  it("nunca usa disabled, para que el foco no se pierda al pulsarlo", () => {
    expect(contactButton(loaded({}, { ...IDLE, ariaDisabled: true }))).not.toMatch(/\sdisabled/);
  });

  it("junto al botón hay una región de estado educada, siempre presente", () => {
    for (const contact of [IDLE, { ariaDisabled: false, message: "Este bien no está disponible.", canRetry: false }]) {
      const html = loaded({}, contact);
      // La primera región es la de la ficha; la segunda, la del botón
      const region = html.match(/<div\b[^>]*role="status"[^>]*>/g)?.[1] ?? "";
      expect(region).toContain('role="status"');
      expect(region).toContain('aria-live="polite"');
    }
  });

  it("el mensaje de error está en la región, como texto", () => {
    const html = loaded({}, { ariaDisabled: false, message: "<b>Sin conexión</b>", canRetry: false });
    expect(html).toContain("&lt;b&gt;Sin conexión&lt;/b&gt;");
  });

  it("«Reintentar» solo aparece si el error se puede reintentar", () => {
    const retryButtons = (html: string) => html.match(/<button\b[^>]*btn-secondary[^>]*>Reintentar<\/button>/g) ?? [];
    expect(retryButtons(loaded())).toHaveLength(0);
    expect(retryButtons(loaded({}, { ariaDisabled: false, message: "x", canRetry: false }))).toHaveLength(0);
    const [retry] = retryButtons(loaded({}, { ariaDisabled: false, message: "x", canRetry: true }));
    expect(retry).toContain('type="button"');
  });
});
