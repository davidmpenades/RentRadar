import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { PlaceField } from "./PlaceField";
import { INITIAL_PLACE_STATE, type PlaceSearchState, type PlaceSuggestion } from "./placeSearch";

const noop = () => {};
const ATTRIBUTION = "Obra derivada de NGMEP CC-BY 4.0 ign.es";

const suggestion = (name: string, province = "Valencia"): PlaceSuggestion => ({
  ine_code: "46250",
  name,
  province,
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
});

const EIGHT = Array.from({ length: 8 }, (_, index) => suggestion(`Municipio ${index + 1}`, `Provincia ${index + 1}`));

const state = (overrides: Partial<PlaceSearchState>): PlaceSearchState => ({ ...INITIAL_PLACE_STATE, ...overrides });
const withResults = (overrides: Partial<PlaceSearchState> = {}) =>
  state({ text: "mun", query: "mun", phase: "results", open: true, results: EIGHT, attribution: ATTRIBUTION, ...overrides });

const field = (current: PlaceSearchState) =>
  renderToStaticMarkup(createElement(PlaceField, { state: current, layout: "narrow", dispatch: noop }));
const tagOf = (html: string, tag: string) => html.match(new RegExp(`<${tag}\\b[^>]*>`))?.[0] ?? "";
const attr = (tag: string, name: string) => tag.match(new RegExp(`\\s${name}="([^"]*)"`, "i"))?.[1];
const textOf = (html: string) =>
  html.replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
const listboxOf = (html: string) => html.match(/<ul\b[^>]*role="listbox"[^>]*>[\s\S]*?<\/ul>/)?.[0] ?? "";
const optionsOf = (html: string) => listboxOf(html).match(/<li\b[^>]*role="option"[^>]*>[\s\S]*?<\/li>/g) ?? [];
const statusOf = (html: string) => html.match(/<div\b[^>]*role="status"[^>]*>[\s\S]*?<\/div>/)?.[0] ?? "";
const buttonsOf = (html: string) => html.match(/<button\b[^>]*>[\s\S]*?<\/button>/g) ?? [];

describe("PlaceField: el campo", () => {
  // Rojo si: la etiqueta no apunta al campo o se confunde con la de «Buscar por título»
  it("asocia al campo la etiqueta «Dónde», distinta de «Buscar por título»", () => {
    const html = field(INITIAL_PLACE_STATE);
    const label = html.match(/<label\b[^>]*\sfor="([^"]*)"[^>]*>([^<]*)<\/label>/);
    expect(label?.[1]).toBe(attr(tagOf(html, "input"), "id"));
    expect(label?.[2]).toBe(es.place.label);
    expect(es.place.label).not.toBe(es.search.label);
  });

  // Rojo si: el campo pierde el rol de cuadro combinado o alguno de sus atributos
  it("es un cuadro combinado con lista", () => {
    const input = tagOf(field(INITIAL_PLACE_STATE), "input");
    expect(attr(input, "role")).toBe("combobox");
    expect(attr(input, "type")).toBe("text");
    expect(attr(input, "aria-autocomplete")).toBe("list");
    expect(attr(input, "aria-expanded")).toBe("false");
  });

  // Rojo si: se pierde alguno de los atributos que protegen el texto y el teclado del móvil
  it("limita a 64, sin autocompletar ni corrector, con el teclado de búsqueda y sin name", () => {
    const html = field(INITIAL_PLACE_STATE);
    const input = tagOf(html, "input");
    expect(attr(input, "maxlength")).toBe("64");
    expect(attr(input, "autocomplete")).toBe("off");
    expect(attr(input, "spellcheck")).toBe("false");
    expect(attr(input, "enterkeyhint")).toBe("search");
    expect(html).not.toMatch(/\sname=/i);
  });

  it("muestra el texto del estado en el campo", () => {
    expect(attr(tagOf(field(state({ text: "val" })), "input"), "value")).toBe("val");
  });

  // Rojo si: el campo anuncia una lista que no existe
  it("con la lista cerrada, aria-controls no apunta a nada y no hay lista", () => {
    const html = field(INITIAL_PLACE_STATE);
    expect(attr(tagOf(html, "input"), "aria-controls")).toBeUndefined();
    expect(listboxOf(html)).toBe("");
  });

  it("con la lista abierta, aria-expanded es true y aria-controls apunta a la lista", () => {
    const html = field(withResults());
    const input = tagOf(html, "input");
    expect(attr(input, "aria-expanded")).toBe("true");
    expect(attr(input, "aria-controls")).toBe(attr(tagOf(listboxOf(html), "ul"), "id"));
  });

  // Rojo si: el campo dice que hay una lista de opciones desplegada cuando la lista abierta solo trae un aviso
  it("con la lista abierta pero solo con un aviso, aria-expanded es false", () => {
    for (const phase of ["pending", "empty", "throttled", "failed"] as const) {
      const html = field(state({ text: "va", query: "va", phase, open: true, retryAfterSeconds: 7 }));
      expect(attr(tagOf(html, "input"), "aria-expanded")).toBe("false");
    }
  });

  // Rojo si: aria-activedescendant apunta a un id que no existe o aparece sin opción activa
  it("aria-activedescendant apunta a la opción activa y solo existe con una", () => {
    expect(attr(tagOf(field(withResults()), "input"), "aria-activedescendant")).toBeUndefined();
    const html = field(withResults({ activeIndex: 2 }));
    const activeId = attr(tagOf(html, "input"), "aria-activedescendant");
    expect(activeId).toBeTruthy();
    const active = optionsOf(html).filter((option) => option.includes("aria-selected=\"true\""));
    expect(active).toHaveLength(1);
    expect(attr(tagOf(active[0] ?? "", "li"), "id")).toBe(activeId);
    expect(textOf(active[0] ?? "")).toContain("Municipio 3");
  });
});

describe("PlaceField: «Borrar lugar»", () => {
  // Rojo si: el botón aparece con el campo vacío
  it("no está con el campo vacío", () => {
    expect(buttonsOf(field(INITIAL_PLACE_STATE))).toHaveLength(0);
  });

  // Rojo si: el botón pierde type=button (enviaría el formulario) o su nombre accesible
  it("con texto es un botón que no envía nada, con nombre accesible y sin texto visible", () => {
    const [button] = buttonsOf(field(state({ text: "val" })));
    expect(attr(tagOf(button ?? "", "button"), "type")).toBe("button");
    expect(attr(tagOf(button ?? "", "button"), "aria-label")).toBe(es.place.clear);
    expect(textOf(button ?? "")).toBe("");
  });
});

describe("PlaceField: la lista", () => {
  it("con 8 resultados pinta 8 opciones en el orden de la API, con nombre y provincia", () => {
    const options = optionsOf(field(withResults()));
    expect(options).toHaveLength(8);
    EIGHT.forEach((item, index) => {
      expect(textOf(options[index] ?? "")).toContain(item.name);
      expect(textOf(options[index] ?? "")).toContain(item.province);
    });
  });

  it("ninguna opción es seleccionada sin opción activa", () => {
    expect(optionsOf(field(withResults())).every((option) => option.includes('aria-selected="false"'))).toBe(true);
  });

  it("la lista tiene nombre accesible", () => {
    expect(attr(tagOf(listboxOf(field(withResults())), "ul"), "aria-label")).toBe(es.place.listLabel);
  });

  // Rojo si: el nombre se pinta como HTML
  it("un nombre con marcado se pinta como texto escapado", () => {
    const html = field(withResults({ results: [suggestion("<b>Hola</b>", "<i>x</i>")] }));
    expect(html).not.toContain("<b>Hola</b>");
    expect(html).toContain("&lt;b&gt;Hola&lt;/b&gt;");
    expect(textOf(optionsOf(html)[0] ?? "")).toContain("<b>Hola</b>");
  });

  // Rojo si: la cita entra en la zona que se desplaza
  it("la cita aparece al pie, fuera de la zona de opciones", () => {
    const html = field(withResults());
    expect(listboxOf(html)).not.toContain(ATTRIBUTION);
    expect(textOf(html)).toContain(ATTRIBUTION);
    expect(html.indexOf(ATTRIBUTION)).toBeGreaterThan(html.indexOf("</ul>"));
  });

  it("sin resultados no hay cita ni opciones", () => {
    const html = field(state({ text: "zzz", query: "zzz", phase: "empty", open: true }));
    expect(textOf(html)).not.toContain(ATTRIBUTION);
    expect(optionsOf(html)).toHaveLength(0);
  });

  it("la lista cerrada no pinta nada, ni siquiera con resultados guardados", () => {
    expect(optionsOf(field(withResults({ open: false })))).toHaveLength(0);
  });
});

describe("PlaceField: estado y anuncio", () => {
  // Rojo si: la región se monta solo cuando hay texto y los lectores no oyen el primer mensaje
  it("la región de estado existe siempre, vacía en reposo", () => {
    expect(statusOf(field(INITIAL_PLACE_STATE))).toMatch(/role="status"/);
    expect(textOf(statusOf(field(INITIAL_PLACE_STATE)))).toBe("");
  });

  it("solo anuncia el número con resultados: 1 municipio y N municipios", () => {
    expect(textOf(statusOf(field(withResults())))).toBe("8 municipios");
    expect(textOf(statusOf(field(withResults({ results: [suggestion("València")] }))))).toBe("1 municipio");
    // El número no se ve: la lista lo dice con las opciones
    const html = field(withResults());
    expect(html.match(/8 municipios/g)).toHaveLength(1);
  });

  it.each([
    { name: "buscando", current: state({ text: "va", query: "va", phase: "pending", open: true }), text: es.place.searching },
    { name: "sin resultados", current: state({ text: "zz", query: "zz", phase: "empty", open: true }), text: es.place.empty },
    { name: "límite", current: state({ text: "va", query: "va", phase: "throttled", open: true, retryAfterSeconds: 7 }), text: "Demasiadas búsquedas. Espera 7 segundos." },
    { name: "límite de 1 segundo", current: state({ text: "va", query: "va", phase: "throttled", open: true, retryAfterSeconds: 1 }), text: es.place.throttledOne },
    { name: "error", current: state({ text: "va", query: "va", phase: "failed", open: true }), text: es.place.failed },
    { name: "mapa no disponible", current: withResults({ phase: "mapUnavailable" }), text: es.place.mapUnavailable },
  ])("en la fase $name el estado se ve en la lista y se anuncia", ({ current, text }) => {
    const html = field(current);
    expect(textOf(statusOf(html))).toBe(text);
    expect(html.split(text).length - 1).toBe(2);
  });

  it("buscando, la lista está abierta con el aviso y sin opciones", () => {
    const html = field(state({ text: "va", query: "va", phase: "pending", open: true }));
    expect(optionsOf(html)).toHaveLength(0);
    expect(listboxOf(html)).toBe("");
  });

  it("con el mapa sin cargar, las opciones siguen a la vista", () => {
    expect(optionsOf(field(withResults({ phase: "mapUnavailable" })))).toHaveLength(8);
  });

  it("«Reintentar» solo aparece en el error genérico", () => {
    const failed = field(state({ text: "va", query: "va", phase: "failed", open: true }));
    expect(buttonsOf(failed).map(textOf)).toContain(es.place.retry);
    for (const other of [
      state({ text: "va", query: "va", phase: "throttled", open: true, retryAfterSeconds: 7 }),
      state({ text: "va", query: "va", phase: "empty", open: true }),
      state({ text: "va", query: "va", phase: "pending", open: true }),
      withResults(),
    ]) {
      expect(buttonsOf(field(other)).map(textOf)).not.toContain(es.place.retry);
    }
  });

  it("nunca se pinta el texto de un error recibido", () => {
    const html = field(state({ text: "va", query: "va", phase: "failed", open: true }));
    expect(textOf(html)).not.toMatch(/HttpStatusError|TypeError|undefined|null/);
  });
});
