import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { CONTACT_URL } from "../landing/contact";
import { CATEGORY_CHIPS } from "../search/categories";
import { PlaceField } from "../search/PlaceField";
import { INITIAL_PLACE_STATE } from "../search/placeSearch";
import type { FilterState } from "../search/filters";
import { classesOf } from "../testing/classesOf";
import { HomePage } from "./HomePage";

const page = (initialFilters?: FilterState) =>
  renderToStaticMarkup(createElement(HomePage, { onNavigate: () => {}, onSearch: () => {}, initialFilters }));
const tagOf = (html: string, tag: string) => html.match(new RegExp(`<${tag}\\b[^>]*>`))?.[0] ?? "";
const buttonsOf = (html: string) => html.match(/<button\b[^>]*>[\s\S]*?<\/button>/g) ?? [];
const attributesOf = (tag: string) =>
  Object.fromEntries([...tag.matchAll(/\s([\w-]+)="([^"]*)"/g)].map((match): [string, string] => [match[1]!, match[2]!]));

describe("HomePage", () => {
  it("tiene un solo título de nivel 1 con el texto aprobado", () => {
    expect(page().match(/<h1\b[^>]*>.*?<\/h1>/g)).toEqual([expect.stringContaining(es.home.title)]);
    expect(es.home.title).toBe("Busca bienes en alquiler");
  });

  it("tiene una sola región principal", () => {
    expect(page().match(/<main\b/g)).toHaveLength(1);
  });

  it("se desplaza dentro de su contenedor, que ocupa toda la zona de contenido", () => {
    const root = page().match(/^<div\b[^>]*>/)?.[0] ?? "";
    expect(classesOf(root)).toEqual(expect.arrayContaining(["h-full", "overflow-y-auto"]));
  });

  it("ofrece «Ver el mapa» como enlace a /map de al menos 44 px", () => {
    const link = page().match(/<a\b[^>]*>[^<]*<\/a>/g)?.find((tag) => tag.includes(es.home.goToMap)) ?? "";
    expect(attributesOf(link).href).toBe("/map");
    expect(classesOf(link)).toEqual(expect.arrayContaining(["btn", "btn-secondary"]));
  });

  describe("el collage de fotos", () => {
    const collage = () => page().match(/<div\b[^>]*home-collage[^>]*>(?:<div\b[^>]*><\/div>)*<\/div>/)?.[0] ?? "";

    it("está oculto a la tecnología de apoyo, con 8 teselas sin texto ni controles", () => {
      const html = collage();
      expect(tagOf(html, "div")).toMatch(/\saria-hidden="true"/);
      expect(html.match(/home-tile-\d/g)).toHaveLength(8);
      expect(html.replace(/<[^>]*>/g, "")).toBe("");
      expect(html).not.toMatch(/<(a|button|input|img)\b|tabindex/);
    });

    it("queda fuera del formulario", () => {
      expect(page().match(/<form\b[\s\S]*<\/form>/)?.[0] ?? "").not.toContain("home-collage");
    });
  });

  describe("la explicación de la demostración", () => {
    const html = () => page();
    const explanation = () => {
      const text = html();
      return text.slice(text.indexOf(es.home.demo.title) - 40, text.indexOf("<footer"));
    };
    const contactLink = () =>
      (html().match(/<a\b[^>]*>[^<]*<\/a>/g) ?? []).find((tag) => tag.includes(es.home.demo.contact)) ?? "";

    it("usa los textos aprobados, literales", () => {
      expect(es.home.demo).toEqual({
        title: "Esto es una demostración",
        intro:
          "RentRadar es una demostración de una plataforma de alquiler de bienes entre particulares y profesionales. Los bienes y las cuentas son de ejemplo: aquí no se alquila, no se paga ni se contacta con nadie.",
        browse:
          "Sin iniciar sesión puedes ver el mapa y los bienes de ejemplo: busca un municipio y mira los de esa zona. Cada bien aparece en una zona aproximada, no en su dirección exacta.",
        question: "¿Quieres entrar con una cuenta de demostración?",
        contact: "Pídela por LinkedIn",
      });
    });

    it("pinta el título como h2 y los tres párrafos, después del formulario", () => {
      const text = html();
      expect(text.indexOf("</form>")).toBeLessThan(text.indexOf(es.home.demo.title));
      expect(text).toMatch(new RegExp(`<h2\\b[^>]*>${es.home.demo.title}</h2>`));
      for (const paragraph of [es.home.demo.intro, es.home.demo.browse, es.home.demo.question]) {
        expect(text).toMatch(new RegExp(`<p\\b[^>]*>${paragraph.replace(/[?.]/g, "\\$&")}</p>`));
      }
    });

    it("enlaza a LinkedIn por https, sin enviar la dirección de origen ni precargar", () => {
      const link = contactLink();
      const { href, rel } = attributesOf(link);
      expect(href).toBe(CONTACT_URL);
      expect(new URL(href ?? "").protocol).toBe("https:");
      expect(new URL(href ?? "").hostname).toMatch(/(^|\.)linkedin\.com$/);
      expect(rel?.split(" ")).toContain("noreferrer");
      expect(classesOf(link)).toEqual(expect.arrayContaining(["btn", "btn-secondary"]));
    });

    it("sin credenciales, sin correo, sin hablar del registro y sin mayúsculas sostenidas", () => {
      const text = explanation().replace(/<[^>]*>/g, " ");
      expect(text).not.toMatch(/@|contraseña|registr/i);
      expect(text).not.toMatch(/\b[A-ZÁÉÍÓÚÑ]{4,}\b/);
    });
  });

  describe("el pie", () => {
    const footer = () => page().match(/<footer\b[^>]*>[\s\S]*?<\/footer>/)?.[0] ?? "";

    it("lleva la cita de los municipios, literal", () => {
      expect(es.footer.credit).toBe("Obra derivada de NGMEP CC-BY 4.0 ign.es");
      expect(footer().replace(/<[^>]*>/g, "")).toBe(es.footer.credit);
    });

    it("es un solo pie, hermano de la región principal y después de ella", () => {
      const html = page();
      expect(html.match(/<footer\b/g)).toHaveLength(1);
      expect(html.indexOf("</main>")).toBeGreaterThan(-1);
      expect(html.indexOf("<footer")).toBeGreaterThan(html.indexOf("</main>"));
    });

    it("no tiene enlaces ni nada enfocable", () => {
      expect(footer()).not.toMatch(/<(a|button|input|select|textarea)\b|tabindex/);
    });
  });

  describe("el formulario de búsqueda", () => {
    it("tiene un solo formulario, de búsqueda y sin otro dentro", () => {
      const html = page();
      expect(html.match(/<form\b/g)).toHaveLength(1);
      expect(tagOf(html, "form")).toMatch(/\srole="search"/);
      expect(html.match(/role="search"/g)).toHaveLength(1);
    });

    it("tiene las secciones «¿Qué buscas?» y «¿Dónde?» como títulos de nivel 2, en ese orden", () => {
      const html = page();
      const form = html.slice(html.indexOf("<form"), html.indexOf("</form>"));
      const titles = (form.match(/<h2\b[^>]*>.*?<\/h2>/g) ?? []).map((h2) => h2.replace(/<[^>]*>/g, ""));
      expect(titles).toEqual(["¿Qué buscas?", "¿Dónde?"]);
      expect([es.home.whatTitle, es.home.whereTitle]).toEqual(titles);
    });

    it("pone el buscador de municipios dentro del único formulario, con su nombre «Dónde»", () => {
      const html = page();
      const form = html.slice(html.indexOf("<form"), html.indexOf("</form>"));
      const place = form.match(/<input\b[^>]*role="combobox"[^>]*>/)?.[0] ?? "";
      expect(place).toMatch(/\sid="place-field"/);
      expect(place).toMatch(/\splaceholder="Municipio…"/);
      expect(form).toMatch(/<label\b[^>]*\sfor="place-field"[^>]*>Dónde<\/label>/);
    });

    it("da al campo de texto el nombre «Buscar por título»", () => {
      const html = page();
      const label = html.match(/<label\b[^>]*\sfor="([^"]*)"[^>]*>([^<]*)<\/label>/);
      expect(tagOf(html, "input")).toContain(`id="${label?.[1]}"`);
      expect(label?.[2]).toBe(es.search.label);
      expect(tagOf(html, "input")).toMatch(/\splaceholder="Buscar…"/);
    });

    it("agrupa los 12 chips bajo «Categorías», uno por categoría y en orden", () => {
      const html = page();
      const group = html.match(/<div\b[^>]*role="group"[^>]*>[\s\S]*?<\/div>/)?.[0] ?? "";
      expect(group).toMatch(/\saria-label="Categorías"/);
      const names = buttonsOf(group).map((chip) => chip.replace(/<[^>]*>/g, ""));
      expect(names).toEqual(CATEGORY_CHIPS.map((slug) => es.categories[slug]));
    });

    it("sin «Quitar filtros» con filtros puestos, y con el texto y la categoría a la vista", () => {
      const html = page({ category: "ski", text: "esqui" });
      expect(html).not.toContain(es.search.clearAll);
      expect(tagOf(html, "input")).toMatch(/\svalue="esqui"/);
      expect(html).toContain('aria-pressed="true"');
      expect(html).toContain(`aria-label="${es.search.clearText}"`);
    });
  });

  describe("el botón «Buscar»", () => {
    it("es el botón de envío del formulario, grande y primario", () => {
      const html = page();
      const form = html.slice(html.indexOf("<form"), html.indexOf("</form>"));
      const submit = (form.match(/<button\b[^>]*>[\s\S]*?<\/button>/g) ?? []).find((button) => /\stype="submit"/.test(button)) ?? "";
      expect(submit.replace(/<[^>]*>/g, "")).toBe(es.home.search);
      expect(es.home.search).toBe("Buscar");
      expect(classesOf(submit)).toEqual(expect.arrayContaining(["btn", "btn-primary", "btn-form"]));
    });

    it("es el único botón de envío", () => {
      expect(page().match(/type="submit"/g)).toHaveLength(1);
    });

    it("«Ver el mapa» queda fuera del formulario, después del botón", () => {
      const html = page();
      expect(html.indexOf(es.home.goToMap)).toBeGreaterThan(html.indexOf("</form>"));
    });
  });

  describe("el aviso de un lugar sin elegir", () => {
    const field = (warning?: { message: string; attempt: number }) =>
      renderToStaticMarkup(
        createElement(PlaceField, { state: INITIAL_PLACE_STATE, placement: "belowField", dispatch: () => {}, warning }),
      );

    it("dice «Elige un municipio de la lista»", () => {
      expect(es.home.placeWarning).toBe("Elige un municipio de la lista");
    });

    it("se anuncia como alerta y el campo lo señala como suyo", () => {
      const html = field({ message: es.home.placeWarning, attempt: 1 });
      const alert = html.match(/<p\b[^>]*role="alert"[^>]*>[\s\S]*?<\/p>/)?.[0] ?? "";
      expect(alert.replace(/<[^>]*>/g, "")).toBe(es.home.placeWarning);
      const input = tagOf(html, "input");
      expect(input).toMatch(/\saria-invalid="true"/);
      const alertId = alert.match(/\sid="([^"]*)"/)?.[1];
      expect(alertId).toBeTruthy();
      expect(input).toContain(`aria-describedby="${alertId}"`);
    });

    it("sin aviso, el campo no lleva ni alerta ni aria-invalid ni aria-describedby", () => {
      const html = field();
      expect(html).not.toContain('role="alert"');
      expect(tagOf(html, "input")).not.toMatch(/aria-invalid|aria-describedby/);
    });
  });
});
