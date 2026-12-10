import { createElement, createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import buttonsCss from "../styles/buttons.css?raw";
import { classesOf } from "../testing/classesOf";
import { AccountDisclosure } from "./AccountDisclosure";

const noop = () => {};

const menu = (logoutPending = false) =>
  renderToStaticMarkup(
    createElement(AccountDisclosure, { logoutPending, onNavigate: noop, onLogout: noop, buttonRef: createRef<HTMLButtonElement>() }),
  );

const logoutTag = (html: string) => html.slice(html.indexOf("<ul")).match(/<button\b[^>]*>/)?.[0] ?? "";
const tagOf = (html: string, name: string) => html.match(new RegExp(`<${name}\\b[^>]*>`))?.[0] ?? "";
const attributesOf = (tag: string) =>
  Object.fromEntries([...tag.matchAll(/\s([\w-]+)="([^"]*)"/g)].map((match): [string, string] => [match[1]!, match[2]!]));

describe("AccountDisclosure", () => {
  describe("el botón", () => {
    const button = () => tagOf(menu(), "button");

    it("tiene nombre accesible, anuncia plegado y apunta a la lista, sin aria-haspopup", () => {
      const attributes = attributesOf(button());
      expect(attributes["aria-label"]).toBe(es.topBar.accountMenu);
      expect(attributes["aria-expanded"]).toBe("false");
      expect(attributes["aria-controls"]).toBe("account-menu");
      expect(attributes.type).toBe("button");
      expect(button()).not.toContain("aria-haspopup");
    });

    it("mide 44 px y no cambia el aspecto de los demás botones", () => {
      expect(classesOf(button())).toEqual(expect.arrayContaining(["btn", "btn-secondary", "size-11", "px-0"]));
      expect(buttonsCss.match(/\.btn \{[^}]*\}/)?.[0] ?? "").toMatch(/min-height:\s*2\.75rem/);
    });

    it("lleva un icono decorativo y ningún texto visible", () => {
      const html = menu();
      const svg = html.match(/<button\b[^>]*>(.*?)<\/button>/s)?.[1] ?? "";
      expect(attributesOf(tagOf(svg, "svg"))["aria-hidden"]).toBe("true");
      expect(svg.replace(/<[^>]*>/g, "")).toBe("");
    });
  });

  describe("la lista", () => {
    const list = () => tagOf(menu(), "ul");

    it("está siempre montada y oculta, con el id al que apunta el botón", () => {
      expect(attributesOf(list()).id).toBe("account-menu");
      expect(list()).toMatch(/\shidden=""/);
    });

    it("va por encima del aviso, sin display propio que anule hidden ni overflow que recorte el foco", () => {
      const classes = classesOf(list());
      expect(classes).toContain("z-30");
      expect(classes).toEqual(expect.arrayContaining(["absolute", "top-full", "right-0"]));
      expect(classes.filter((name) => /^(flex|block|grid|inline|overflow)/.test(name))).toEqual([]);
    });

    it("sale detrás del botón en el DOM: Tab recorre botón, «Mi perfil» y «Salir»", () => {
      const html = menu();
      expect(html.indexOf("<button")).toBeLessThan(html.indexOf('href="/profile"'));
      expect(html.indexOf('href="/profile"')).toBeLessThan(html.indexOf(es.topBar.logout));
    });

    it("las dos opciones miden 44 px de alto y todo el ancho", () => {
      const html = menu();
      const link = html.match(/<a\b[^>]*>/)?.[0] ?? "";
      const logout = logoutTag(html);
      for (const tag of [link, logout]) {
        expect(classesOf(tag)).toEqual(expect.arrayContaining(["min-h-11", "w-full"]));
      }
      expect(attributesOf(logout).type).toBe("button");
    });

    it("«Salir» en curso usa aria-disabled y no disabled, para conservar el foco", () => {
      const logout = logoutTag(menu(true));
      expect(logout).toMatch(/aria-disabled="true"/);
      expect(logout).not.toMatch(/\sdisabled(=|\s|>)/);
    });

    it("«Salir» libre no lleva aria-disabled", () => {
      expect(menu()).not.toContain("aria-disabled");
    });
  });
});
