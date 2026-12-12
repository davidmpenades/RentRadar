import { createElement, createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import type { TopBarAction } from "../session/sessionState";
import buttonsCss from "../styles/buttons.css?raw";
import { classesOf } from "../testing/classesOf";
import { TopBar } from "./TopBar";

const noop = () => {};
const ACTIONS: TopBarAction[] = ["none", "anonymous", "account"];

const bar = (action: TopBarAction, logoutPending = false, unreadCount: number | null = null) =>
  renderToStaticMarkup(
    createElement(TopBar, {
      action,
      path: "/map",
      logoutPending,
      unreadCount,
      unreadAnnouncement: "",
      onNavigate: noop,
      onLogout: noop,
      accountButtonRef: createRef<HTMLButtonElement>(),
    }),
  );

const links = (html: string) => html.match(/<a\b[^>]*>.*?<\/a>/g) ?? [];
const buttons = (html: string) => html.match(/<button\b[^>]*>.*?<\/button>/g) ?? [];
const attributesOf = (tag: string) =>
  Object.fromEntries([...tag.matchAll(/\s([\w-]+)="([^"]*)"/g)].map((match): [string, string] => [match[1]!, match[2]!]));

describe("TopBar", () => {
  it.each(ACTIONS)("con %s la marca es un enlace a / de al menos 44 px", (action) => {
    const brand = links(bar(action)).find((tag) => tag.includes(es.topBar.brand));
    expect(brand).toBeDefined();
    expect(brand).toMatch(/href="\/"/);
    expect(classesOf(brand ?? "")).toContain("min-h-11");
  });

  describe("la marca", () => {
    const brand = () => links(bar("none")).find((tag) => tag.includes(es.topBar.brand)) ?? "";

    it("también mide 44 px de ancho: el icono solo ocupa 36", () => {
      expect(classesOf(brand())).toEqual(expect.arrayContaining(["min-h-11", "min-w-11"]));
    });

    it("lleva el icono del sitio como imagen decorativa de 36 × 36 px", () => {
      const image = brand().match(/<img\b[^>]*>/)?.[0] ?? "";
      expect(attributesOf(image)).toEqual({ src: "/icon.svg", alt: "", width: "36", height: "36" });
    });

    it("lleva el nombre en un span que el traductor no toca, dentro del enlace", () => {
      const name = brand().match(/<span\b[^>]*>RentRadar<\/span>/)?.[0] ?? "";
      expect(attributesOf(name).translate).toBe("no");
    });

    it("oculta el nombre a la vista por debajo de 900 px sin quitarlo del nombre accesible", () => {
      const name = brand().match(/<span\b[^>]*>RentRadar<\/span>/)?.[0] ?? "";
      const classes = classesOf(name);
      expect(classes).toEqual(expect.arrayContaining(["sr-only", "min-[900px]:not-sr-only"]));
      expect(classes).not.toContain("hidden");
    });
  });

  it.each(ACTIONS)("con %s la barra mide siempre 56 px y no se encoge: aparecer una acción no la mueve", (action) => {
    const header = bar(action).match(/<header\b[^>]*>/)?.[0] ?? "";
    expect(classesOf(header)).toEqual(expect.arrayContaining(["h-14", "shrink-0"]));
  });

  it("mientras no se sabe si hay sesión no hay acciones de sesión", () => {
    const html = bar("none");
    expect(links(html)).toHaveLength(1);
    expect(buttons(html)).toHaveLength(0);
    expect(html).not.toContain(es.topBar.login);
    expect(html).not.toContain(es.topBar.register);
    expect(html).not.toContain(es.topBar.logout);
  });

  describe("sin sesión", () => {
    const html = bar("anonymous");
    const login = () => links(html).find((tag) => tag.includes(es.topBar.login)) ?? "";
    const register = () => links(html).find((tag) => tag.includes(es.topBar.register)) ?? "";

    it("muestra «Entrar» a /login como botón secundario y «Registrarse» a /register como principal", () => {
      expect(login()).toMatch(/href="\/login"/);
      expect(classesOf(login())).toEqual(expect.arrayContaining(["btn", "btn-secondary"]));
      expect(register()).toMatch(/href="\/register"/);
      expect(classesOf(register())).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
      expect(es.topBar.login).toBe("Entrar");
      expect(es.topBar.register).toBe("Registrarse");
    });

    it("«Entrar» va antes que «Registrarse», juntos en un grupo, y no hay «Salir»", () => {
      expect(html.indexOf('href="/login"')).toBeGreaterThan(-1);
      expect(html.indexOf('href="/login"')).toBeLessThan(html.indexOf('href="/register"'));
      const group = html.match(/<div\b[^>]*>(?:(?!<\/div>).)*<\/div>/s)?.[0] ?? "";
      expect(classesOf(group)).toEqual(expect.arrayContaining(["flex", "items-center", "gap-2"]));
      expect(group).toContain('href="/login"');
      expect(group).toContain('href="/register"');
      expect(buttons(html)).toHaveLength(0);
    });

    it("los dos son botones de al menos 44 px", () => {
      const rule = buttonsCss.match(/\.btn \{[^}]*\}/)?.[0] ?? "";
      expect(rule).toMatch(/min-height:\s*2\.75rem/);
      expect(rule).toMatch(/min-width:\s*2\.75rem/);
      expect(classesOf(login())).toContain("btn");
      expect(classesOf(register())).toContain("btn");
    });
  });

  describe("con sesión", () => {
    const html = bar("account");

    it("muestra el botón del menú de la cuenta y no «Entrar», «Registrarse» ni un «Salir» suelto", () => {
      expect(html).toContain(`aria-label="${es.topBar.accountMenu}"`);
      expect(html).not.toContain("/register");
      expect(html).not.toContain("/login");
      // «Salir» solo existe dentro de la lista del menú
      const list = html.match(/<ul\b[^>]*>.*<\/ul>/s)?.[0] ?? "";
      expect(list).toContain(es.topBar.logout);
      expect(html.replace(list, "")).not.toContain(es.topBar.logout);
    });

    it("la lista lleva «Mi perfil» a /profile y «Salir», y empieza oculta", () => {
      const list = html.match(/<ul\b[^>]*>.*<\/ul>/s)?.[0] ?? "";
      expect(list).toMatch(/^<ul\b[^>]*\shidden=""/);
      expect(links(list)).toHaveLength(1);
      expect(links(list)[0]).toMatch(/href="\/profile"/);
      expect(links(list)[0]).toContain(es.topBar.profile);
      expect(buttons(list)).toHaveLength(1);
      expect(es.topBar.profile).toBe("Mi perfil");
      expect(es.topBar.accountMenu).toBe("Menú de la cuenta");
      expect(es.topBar.logout).toBe("Salir");
    });
  });

  describe("la campana de mensajes", () => {
    const bell = (html: string) => links(html).find((tag) => tag.includes('href="/messages"')) ?? "";

    it.each<TopBarAction>(["none", "anonymous"])("con %s la barra no la tiene", (action) => {
      expect(bar(action, false, 3)).not.toContain("/messages");
    });

    it("con sesión es un enlace a /messages de 44 × 44 px", () => {
      const link = bell(bar("account"));
      expect(link).not.toBe("");
      expect(classesOf(link)).toEqual(expect.arrayContaining(["btn", "size-11", "px-0"]));
    });

    it("va antes que el botón de la cuenta, en el mismo grupo a la derecha", () => {
      const html = bar("account");
      expect(html.indexOf('href="/messages"')).toBeLessThan(html.indexOf(`aria-label="${es.topBar.accountMenu}"`));
      const group = html.match(/<div class="flex items-center gap-2">.*?<div class="relative"/s)?.[0] ?? "";
      expect(group).toContain('href="/messages"');
    });

    it("su nombre lleva el número de no leídos", () => {
      expect(bell(bar("account", false, 3))).toContain("Mensajes: 3 conversaciones con mensajes sin leer");
    });
  });

  it.each(ACTIONS)("con %s nunca hay un email en la barra", (action) => {
    expect(bar(action)).not.toContain("@");
  });
});
