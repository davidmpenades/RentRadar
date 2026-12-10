import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { components } from "../api/schema.gen";
import { es } from "../i18n/es";
import type { ViewState } from "../state/viewState";
import { classesOf } from "../testing/classesOf";
import { AssetCard } from "./AssetCard";
import { ResultsPanel } from "./ResultsPanel";

type PublicAsset = components["schemas"]["PublicAsset"];

function asset(n: number, overrides: Partial<PublicAsset> = {}): PublicAsset {
  return {
    public_id: `3f0c1f2e-5b7a-4c1d-9e8f-0a1b2c3d4e${String(n).padStart(2, "0")}`,
    title: `Bien ${n}`,
    category_slug: "kayak",
    category_name: "Kayak",
    price: "12.50",
    currency: "EUR",
    price_unit: "day",
    privacy_radius: 500,
    latitude: 39.45,
    longitude: -0.37,
    photo_id: null,
    ...overrides,
  };
}

const escape = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;");
const HOSTILE = ["<img src=x onerror=alert(1)>", "<script>alert(1)</script>", '"><svg onload=alert(1)>', "&lt;b&gt;"];
const noop = () => {};
const NBSP = String.fromCharCode(160);
const panel = (view: ViewState, folded = false) =>
  renderToStaticMarkup(
    createElement(ResultsPanel, {
      view,
      folded,
      onRetry: noop,
      onReset: noop,
      onClearFilters: noop,
      onClearSelection: noop,
      onOpenAsset: noop,
    }),
  );
const card = (item: PublicAsset) => renderToStaticMarkup(createElement("ul", null, createElement(AssetCard, { asset: item, onOpen: noop })));
const imgTags = (html: string) => html.match(/<img\b[^>]*>/g) ?? [];
const asideTag = (html: string) => html.match(/<aside\b[^>]*>/)?.[0] ?? "";

describe("AssetCard: el texto del anuncio es texto", () => {
  it.each(HOSTILE)("el título %s sale escapado y dentro de <bdi>", (title) => {
    const html = card(asset(1, { title }));
    expect(html).toContain(`<bdi>${escape(title)}</bdi>`);
    expect(html).not.toContain("<img src=x");
    expect(html).not.toContain("<script");
    expect(html).not.toContain("<svg onload");
    expect(html).not.toMatch(/<b>/);
  });

  it.each(HOSTILE)("el nombre de la categoría %s sale escapado", (category_name) => {
    const html = card(asset(1, { category_name }));
    expect(html).not.toContain("<img src=x");
    expect(html).not.toContain("<script");
    expect(html).not.toContain("<svg onload");
    expect(html).toContain(escape(category_name));
  });

  it("es un único enlace a la ficha del bien, de 44 px como mínimo, sin botones ni tabindex", () => {
    const item = asset(1);
    const html = card(item);
    const links = html.match(/<a\b[^>]*>/g) ?? [];
    expect(links).toHaveLength(1);
    expect(links[0]).toContain(`href="/map/assets/${item.public_id}"`);
    expect(classesOf(links[0] ?? "")).toContain("min-h-11");
    expect(html).not.toMatch(/<(button|input|select|textarea)\b/);
    expect(html).not.toContain("tabindex");
  });

  it("el nombre del enlace es el texto de la tarjeta: título, categoría, zona y precio", () => {
    const html = card(asset(1, { title: "Kayak doble", price: "12.50" })).replaceAll(NBSP, " ");
    const inside = html.match(/<a\b[^>]*>([\s\S]*)<\/a>/)?.[1] ?? "";
    for (const part of ["Kayak doble", "Kayak", "Zona de unos 500 m", "12,50 €", "día"]) expect(inside).toContain(part);
  });

  it("lleva una sola imagen decorativa, con alt vacío", () => {
    const tags = imgTags(card(asset(1)));
    expect(tags).toHaveLength(1);
    expect(tags[0]).toContain('alt=""');
  });

  it("la miniatura tiene las esquinas de 16 px de la tarjeta", () => {
    expect(classesOf(imgTags(card(asset(1)))[0] ?? "")).toContain("rounded-2xl");
  });

  it("enseña el nombre de la categoría, la zona y el precio", () => {
    const html = card(asset(1, { privacy_radius: 2000, price: "30.00", price_unit: "week" })).replaceAll(String.fromCharCode(160), " ");
    expect(html).toContain("Kayak");
    expect(html).toContain("Zona de unos 2 km");
    expect(html).toContain("30 €");
    expect(html).toContain("semana");
  });

  it("une el importe, la barra y la unidad con espacios duros, para que no se parta ni antes ni después de la barra", () => {
    const html = card(asset(1, { price: "12.50", price_unit: "day" }));
    expect(html).toContain(`</span>${NBSP}/${NBSP}día`);
    expect(html).not.toContain("</span> / día");
    expect(html).not.toContain(`/ día`);
  });

  it("usa la imagen de other si el slug es hostil", () => {
    const hostile = imgTags(card(asset(1, { category_slug: "__proto__" })))[0];
    const other = imgTags(card(asset(1, { category_slug: "other" })))[0];
    expect(hostile).toBe(other);
  });
});

describe("ResultsPanel", () => {
  it("pinta una tarjeta y una imagen por bien, todas con alt vacío", () => {
    const cards = [1, 2, 3, 4, 5].map((n) => asset(n, { title: HOSTILE[n % HOSTILE.length]! }));
    const html = panel({ kind: "results", cards, incomplete: false, filtered: false });
    expect(html.match(/<li\b/g)).toHaveLength(cards.length);
    const images = imgTags(html);
    expect(images).toHaveLength(cards.length);
    for (const image of images) expect(image).toContain('alt=""');
    expect(html).toContain("5 bienes en esta zona");
  });

  it("lleva siempre la región de estado en los estados con panel", () => {
    const views: ViewState[] = [
      { kind: "loading" },
      { kind: "results", cards: [asset(1)], incomplete: false, filtered: false },
      { kind: "empty", canReset: true, filtered: false },
      { kind: "zoomIn", canReset: false },
      { kind: "error", failure: "network" },
    ];
    for (const view of views) {
      const html = panel(view);
      expect(html).toMatch(/role="status"/);
      expect(html).toContain('aria-live="polite"');
    }
  });

  it("no enseña el aviso de ubicación aproximada en ningún estado", () => {
    const views: ViewState[] = [
      { kind: "loading" },
      { kind: "results", cards: [asset(1)], incomplete: true, filtered: false },
      { kind: "empty", canReset: true, filtered: false },
      { kind: "zoomIn", canReset: true },
      { kind: "error", failure: "unexpected" },
      { kind: "styleError" },
    ];
    for (const view of views) expect(panel(view)).not.toContain("Ubicación aproximada");
    expect(Object.hasOwn(es.map, "notice")).toBe(false);
  });

  it("con el estilo fallido no pinta nada: ni panel, ni cabecera, ni lista, ni botones", () => {
    expect(panel({ kind: "styleError" })).toBe("");
  });

  it("anuncia la carga en la región de estado", () => {
    expect(panel({ kind: "loading" })).toContain("Buscando bienes…");
  });

  it("ofrece volver a la zona inicial solo si se puede", () => {
    expect(panel({ kind: "empty", canReset: true, filtered: false })).toContain("Volver a la zona inicial");
    expect(panel({ kind: "empty", canReset: false, filtered: false })).not.toContain("Volver a la zona inicial");
    expect(panel({ kind: "zoomIn", canReset: true })).toContain("Volver a la zona inicial");
    expect(panel({ kind: "zoomIn", canReset: false })).not.toContain("Volver a la zona inicial");
  });

  // Rojo si: la cabecera vuelve a ser un <p> o sale fuera de la región de estado
  it.each<[string, ViewState]>([
    ["carga", { kind: "loading" }],
    ["resultados", { kind: "results", cards: [asset(1)], incomplete: false, filtered: false }],
    ["vacío", { kind: "empty", canReset: false, filtered: false }],
    ["acerca el mapa", { kind: "zoomIn", canReset: false }],
    ["error", { kind: "error", failure: "network" }],
  ])("pinta la cabecera como h2 dentro de la región de estado (%s)", (_name, view) => {
    expect(panel(view)).toMatch(/<div role="status" aria-live="polite"><h2\b/);
  });

  // Rojo si: falta «Quitar filtros» en el vacío con filtros, o aparece sin filtros o con resultados
  it("pinta «Quitar filtros» solo en el vacío con filtros", () => {
    const filtered = panel({ kind: "empty", canReset: false, filtered: true });
    expect(filtered).toContain("No hay bienes en esta zona con estos filtros");
    expect(filtered).toContain(">Quitar filtros<");
    const plain = panel({ kind: "empty", canReset: false, filtered: false });
    expect(plain).not.toContain("Quitar filtros");
    const results = panel({ kind: "results", cards: [asset(1)], incomplete: false, filtered: true });
    expect(results).not.toContain("Quitar filtros");
  });

  // Rojo si: «Quitar filtros» sustituye a «Volver a la zona inicial», cambia el orden, o este sale ya en la vista inicial
  it("en el vacío con filtros ofrece volver a la zona inicial solo si se puede", () => {
    const away = panel({ kind: "empty", canReset: true, filtered: true });
    expect(away).toContain(">Volver a la zona inicial<");
    expect(away.indexOf("Quitar filtros")).toBeGreaterThan(-1);
    expect(away.indexOf("Quitar filtros")).toBeLessThan(away.indexOf("Volver a la zona inicial"));
    const buttons = away.match(/<button\b[^>]*>/g) ?? [];
    expect(buttons).toHaveLength(2);
    for (const button of buttons) expect(classesOf(button)).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
    const home = panel({ kind: "empty", canReset: false, filtered: true });
    expect(home).toContain(">Quitar filtros<");
    expect(home).not.toContain("Volver a la zona inicial");
  });

  it.each(["network", "timeout", "server", "throttled", "invalid", "unexpected"] as const)(
    "el error %s lleva su mensaje y el botón Reintentar, sin lista",
    (failure) => {
      const html = panel({ kind: "error", failure });
      expect(html).toContain(es.panel.errors[failure]);
      expect(html).toContain(">Reintentar<");
      expect(html).not.toContain("<ul");
    },
  );

  it.each<[string, ViewState]>([
    ["resultados", { kind: "results", cards: [asset(1)], incomplete: false, filtered: false }],
    ["error", { kind: "error", failure: "network" }],
    ["vacío", { kind: "empty", canReset: true, filtered: false }],
    ["carga", { kind: "loading" }],
  ])("la cabecera (%s) es enfocable por código y contiene la región de estado y los botones", (_name, view) => {
    const html = panel(view);
    expect(html.match(/tabindex="-1"/g)).toHaveLength(1);
    const header = html.indexOf('tabindex="-1"');
    const status = html.indexOf('role="status"');
    expect(header).toBeLessThan(status);
    const button = html.indexOf("<button");
    if (button !== -1) expect(button).toBeGreaterThan(status);
    // La cabecera se cierra antes de la lista, que se desplaza por debajo y no forma parte de ella
    const list = html.indexOf("<ul");
    if (list !== -1) expect(html.slice(header, list).match(/<\/div>/g)?.length).toBeGreaterThanOrEqual(3);
  });

  it("es una sola superficie de cristal y se marca para anclar el aviso", () => {
    const views: ViewState[] = [
      { kind: "loading" },
      { kind: "results", cards: [asset(1)], incomplete: false, filtered: false },
      { kind: "empty", canReset: true, filtered: false },
      { kind: "zoomIn", canReset: false },
      { kind: "error", failure: "network" },
    ];
    for (const view of views) {
      const aside = asideTag(panel(view));
      expect(classesOf(aside)).toContain("glass");
      expect(aside).toMatch(/\sdata-results-panel=""/);
    }
  });

  it("desplegado, la altura sale de la variable del panel y la superficie no lleva fondo ni sombra propios", () => {
    const classes = classesOf(asideTag(panel({ kind: "loading" }, false)));
    expect(classes).toContain("h-(--panel-height)");
    expect(classes).not.toContain("sr-only");
    for (const old of ["h-[40dvh]", "min-h-60", "bg-sky", "shadow-lg"]) expect(classes).not.toContain(old);
  });

  it("desplegado, redondea las esquinas superiores por debajo de 900 px y las derechas desde 900 px", () => {
    const classes = classesOf(asideTag(panel({ kind: "loading" }, false)));
    expect(classes).toEqual(expect.arrayContaining(["rounded-t-surface", "min-[900px]:rounded-t-none", "min-[900px]:rounded-r-surface"]));
  });

  it("ni la lista ni las tarjetas llevan una superficie propia", () => {
    const html = panel({ kind: "results", cards: [asset(1), asset(2)], incomplete: false, filtered: false });
    const tags = [...(html.match(/<ul\b[^>]*>/g) ?? []), ...(html.match(/<li\b[^>]*>/g) ?? [])];
    expect(tags).toHaveLength(3);
    for (const tag of tags) {
      for (const name of classesOf(tag)) expect(name).not.toMatch(/^(glass|bg-|backdrop-|shadow-)/);
    }
  });

  it("los botones son botones principales", () => {
    for (const view of [{ kind: "error", failure: "network" }, { kind: "empty", canReset: true, filtered: false }] satisfies ViewState[]) {
      const buttons = panel(view).match(/<button\b[^>]*>/g) ?? [];
      expect(buttons.length).toBeGreaterThan(0);
      for (const button of buttons) expect(classesOf(button)).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
    }
  });
});

describe("ResultsPanel con selección", () => {
  const selection = (count: number): ViewState => ({
    kind: "selection",
    cards: Array.from({ length: count }, (_, index) => asset(index + 1)),
  });

  it("pinta una tarjeta por bien de la selección y la cabecera del punto", () => {
    const html = panel(selection(2));
    expect(html.match(/<li\b/g)).toHaveLength(2);
    expect(html).toContain("2 bienes en este punto");
    expect(html).not.toMatch(/\d bienes? en esta zona/);
  });

  // Rojo si: falta «Ver todos», sale fuera de la cabecera o no es un botón principal
  it("ofrece «Ver todos» como botón principal dentro de la cabecera y antes de la lista", () => {
    const html = panel(selection(2));
    const buttons = html.match(/<button\b[^>]*>/g) ?? [];
    expect(buttons).toHaveLength(1);
    expect(classesOf(buttons[0] ?? "")).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
    expect(html).toContain(">Ver todos<");
    expect(html.indexOf("Ver todos")).toBeGreaterThan(html.indexOf('role="status"'));
    expect(html.indexOf("Ver todos")).toBeLessThan(html.indexOf("<ul"));
  });

  it("la cabecera sigue siendo un h2 dentro de la región de estado y es enfocable", () => {
    const html = panel(selection(1));
    expect(html).toMatch(/<div role="status" aria-live="polite"><h2\b[^>]*>1 bien en este punto<\/h2>/);
    expect(html.match(/tabindex="-1"/g)).toHaveLength(1);
  });

  it.each<[string, ViewState]>([
    ["resultados", { kind: "results", cards: [asset(1)], incomplete: false, filtered: false }],
    ["vacío", { kind: "empty", canReset: true, filtered: true }],
    ["error", { kind: "error", failure: "network" }],
  ])("no ofrece «Ver todos» en %s", (_name, view) => {
    expect(panel(view)).not.toContain("Ver todos");
  });

  it("plegado no monta lista ni botón, pero conserva la región de estado con su texto", () => {
    const html = panel(selection(2), true);
    expect(html).not.toMatch(/<(ul|li|img|button|a)\b/);
    expect(html).toContain("2 bienes en este punto");
  });
});

describe("ResultsPanel plegado", () => {
  const FOLDED_VIEWS: [string, ViewState][] = [
    ["carga", { kind: "loading" }],
    ["resultados", { kind: "results", cards: [asset(1), asset(2)], incomplete: false, filtered: false }],
    ["resultados incompletos", { kind: "results", cards: [asset(1)], incomplete: true, filtered: true }],
    ["vacío con filtros y vista alejada", { kind: "empty", canReset: true, filtered: true }],
    ["acerca el mapa", { kind: "zoomIn", canReset: true }],
    ["error", { kind: "error", failure: "network" }],
  ];
  const statusOf = (html: string) => /<div role="status" aria-live="polite">(.*?)<\/div>/.exec(html)?.[1];
  // Nombres de las etiquetas que abren hasta la región de estado: si coinciden, React la conserva montada al plegar
  const tagsUntilStatus = (html: string) => html.slice(0, html.indexOf('role="status"')).match(/<\w+/g);

  // Rojo si: el plegado no se marca en el aside, o se marca también desplegado
  it("se marca con data-folded solo plegado y conserva data-results-panel", () => {
    for (const [, view] of FOLDED_VIEWS) {
      expect(asideTag(panel(view, true))).toMatch(/\sdata-folded=""/);
      expect(asideTag(panel(view, true))).toMatch(/\sdata-results-panel=""/);
      expect(panel(view, false)).not.toContain("data-folded");
    }
  });

  // Rojo si: queda una tarjeta, una lista, una imagen o un botón de acción
  it.each(FOLDED_VIEWS)("(%s) no monta ni lista, ni tarjetas, ni imágenes, ni botones", (_name, view) => {
    const html = panel(view, true);
    expect(html).not.toMatch(/<(ul|li|img|button|a|input)\b/);
    for (const text of ["Quitar filtros", "Reintentar", "Volver a la zona inicial"]) expect(html).not.toContain(text);
  });

  // Rojo si: la región se desmonta, cambia de sitio en el árbol o cambia su texto al plegar
  it.each(FOLDED_VIEWS)("(%s) conserva la región de estado, en el mismo sitio del árbol y con el mismo texto", (_name, view) => {
    const folded = panel(view, true);
    const open = panel(view, false);
    expect(folded).toMatch(/role="status"/);
    expect(folded).toContain('aria-live="polite"');
    expect(statusOf(folded)).toBeDefined();
    expect(statusOf(folded)).not.toBe("");
    expect(statusOf(folded)).toBe(statusOf(open));
    expect(tagsUntilStatus(folded)).toEqual(tagsUntilStatus(open));
  });

  it("el texto de la región plegada es el de cada estado", () => {
    expect(statusOf(panel({ kind: "loading" }, true))).toContain("Buscando bienes…");
    expect(statusOf(panel({ kind: "results", cards: [asset(1), asset(2)], incomplete: false, filtered: false }, true))).toContain("2 bienes en esta zona");
    expect(statusOf(panel({ kind: "empty", canReset: false, filtered: true }, true))).toContain("con estos filtros");
    expect(statusOf(panel({ kind: "error", failure: "timeout" }, true))).toContain(es.panel.errors.timeout);
  });

  // Rojo si: se oculta con display:none, hidden, aria-hidden o inert (la región dejaría de anunciar) o si la superficie sigue pintada
  it("se oculta a la vista con la técnica de solo lectores, no del árbol de accesibilidad", () => {
    for (const [, view] of FOLDED_VIEWS) {
      const aside = asideTag(panel(view, true));
      const classes = classesOf(aside);
      expect(classes).toContain("sr-only");
      for (const painted of ["glass", "h-(--panel-height)", "rounded-t-surface", "min-[900px]:w-[400px]"]) expect(classes).not.toContain(painted);
      for (const hiding of ["hidden", "invisible", "collapse", "opacity-0"]) expect(classes).not.toContain(hiding);
      expect(aside).not.toMatch(/\s(hidden|inert|aria-hidden)\b/);
      expect(aside).not.toMatch(/style="[^"]*(display|visibility)/);
    }
  });

  it("sigue siendo el aside con su nombre accesible", () => {
    const aside = asideTag(panel({ kind: "loading" }, true));
    expect(aside).toContain(`aria-label="${es.panel.label}"`);
  });

  it("con el estilo fallido no pinta nada, plegado o no", () => {
    expect(panel({ kind: "styleError" }, true)).toBe("");
    expect(panel({ kind: "styleError" }, false)).toBe("");
  });
});

