import { createElement, createRef } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import type { OwnAsset } from "../api/ownAssets";
import { formatPrice } from "../i18n/format";
import { es } from "../i18n/es";
import { classesOf } from "../testing/classesOf";
import { INITIAL_DISPLAY_NAME } from "./displayNameState";
import { ProfileView } from "./ProfileView";
import type { OwnAssetsView } from "./profileState";

const asset = (overrides: Partial<OwnAsset> = {}): OwnAsset => ({
  public_id: crypto.randomUUID(),
  title: "Kayak doble",
  category_slug: "kayak",
  category_name: "Kayak",
  price: "12.50",
  currency: "EUR",
  price_unit: "day",
  status: "active",
  photos: [],
  location_is_municipality_center: false,
  ...overrides,
});

const LOADING: OwnAssetsView = { kind: "loading" };
const DISPLAY_NAME = { state: INITIAL_DISPLAY_NAME, onTextChange: () => {}, onSave: () => {}, onRetryLoad: () => {} };

const view = (email: string, assets: OwnAssetsView = LOADING) =>
  renderToStaticMarkup(
    createElement(ProfileView, { email, displayName: DISPLAY_NAME, view: assets, onRetry: () => {}, onOpenAsset: () => {}, statusRef: createRef<HTMLDivElement>() }),
  );

const tagOf = (html: string, name: string) => html.match(new RegExp(`<${name}\\b[^>]*>`))?.[0] ?? "";

describe("ProfileView: la cuenta", () => {
  it("tiene un solo título de nivel 1 y una región principal", () => {
    const html = view("ana@example.com");

    expect(html.match(/<h1\b/g)).toHaveLength(1);
    expect(html).toContain(`>${es.profile.title}</h1>`);
    expect(html.match(/<main\b/g)).toHaveLength(1);
  });

  it("enseña el email de la cuenta con su etiqueta", () => {
    const html = view("ana@example.com");

    expect(html).toContain(`<dt`);
    expect(html).toContain(es.profile.email);
    expect(html).toMatch(/<bdi>ana@example\.com<\/bdi>/);
  });

  it("pinta el email como texto: nunca como marcado", () => {
    const html = view('<b onclick="x()">a</b>@example.com');

    expect(html).not.toContain("<b ");
    expect(html).toContain("&lt;b onclick=");
  });
});

describe("ProfileView: los bienes", () => {
  it("la región de estado está siempre, con el título «Mis bienes» y un role=status", () => {
    for (const state of [LOADING, { kind: "empty" }, { kind: "error", failure: "network" }] as OwnAssetsView[]) {
      const html = view("ana@example.com", state);
      expect(html).toMatch(/<h2 id="profile-assets-title"[^>]*>Mis bienes<\/h2>/);
      expect(tagOf(html, "div").length).toBeGreaterThan(0);
      expect(html).toMatch(/<div[^>]*role="status"[^>]*>/);
    }
  });

  it("cargando: el texto va en la región de estado, con el h1 y el email ya presentes y sin lista", () => {
    const html = view("ana@example.com", LOADING);

    expect(html).toMatch(/role="status"[^>]*>Cargando los bienes…<\/div>/);
    expect(html).not.toContain("<ul");
    expect(html).toContain("ana@example.com");
  });

  it("vacío: el texto de la spec y ni lista ni error ni botón", () => {
    const html = view("ana@example.com", { kind: "empty" });

    expect(html).toMatch(/role="status"[^>]*>Esta cuenta aún no tiene bienes\.<\/div>/);
    expect(html).not.toContain("<ul");
    expect(html).not.toContain("<button");
  });

  it("con bienes: un ul asociado al título con un li por bien, en el orden recibido", () => {
    const assets = [
      asset({ title: "Primero", price: "8.00", price_unit: "hour", status: "paused", category_slug: "piragua", category_name: "Piragua" }),
      asset({ title: "Segundo" }),
    ];
    const html = view("ana@example.com", { kind: "results", assets, incomplete: false });

    expect(tagOf(html, "ul")).toContain('aria-labelledby="profile-assets-title"');
    expect(html.match(/<li\b/g)).toHaveLength(2);
    expect(html.indexOf("Primero")).toBeLessThan(html.indexOf("Segundo"));
    expect(html).toMatch(/role="status"[^>]*>2 bienes<\/div>/);
  });

  it("cada tarjeta lleva título, categoría, precio y estado en texto", () => {
    const asset1 = asset({ title: "Primero", price: "8.00", price_unit: "hour", status: "paused", category_slug: "piragua", category_name: "Piragua" });
    const html = view("ana@example.com", { kind: "results", assets: [asset1], incomplete: false });
    const item = html.match(/<li\b.*<\/li>/s)?.[0] ?? "";
    const price = formatPrice("8.00", "hour");

    expect(item).toMatch(/<bdi>Primero<\/bdi>/);
    expect(item).toContain("Piragua");
    expect(item).toContain(price.amount);
    expect(item).toContain(price.unit);
    expect(item).toContain(">Pausado<");
    expect(item).not.toContain(">Activo<");
  });

  it.each([
    ["sin bienes", []],
    ["con bienes", [asset()]],
  ])("ofrece añadir un bien %s", (_name, assets) => {
    const html = view("ana@example.com", { kind: "results", assets, incomplete: false });

    expect(html).toContain(`href="/profile/assets/new"`);
    expect(html).toContain(es.profile.addAsset);
  });

  it("cada tarjeta es un enlace a la página del bien propio", () => {
    const own = asset();
    const html = view("ana@example.com", { kind: "results", assets: [own], incomplete: false });

    expect(html).toMatch(new RegExp(`<li\\b[^>]*><a href="/profile/assets/${own.public_id}"`));
  });

  it("con fotos, la miniatura es la de la portada por la lectura privada y nunca por la pública", () => {
    const own = asset({
      photos: [
        { public_id: "00000000-0000-4000-8000-000000000001", width: 1600, height: 1200 },
        { public_id: "00000000-0000-4000-8000-000000000002", width: 1600, height: 1200 },
      ],
    });
    const html = view("ana@example.com", { kind: "results", assets: [own], incomplete: false });
    const image = tagOf(html, "img");

    expect(image).toContain(`src="/api/v1/me/assets/${own.public_id}/photos/00000000-0000-4000-8000-000000000001/thumb/"`);
    expect(html).not.toContain("/api/v1/public/");
    expect(image).toContain('alt=""');
    expect(image).toContain('width="96"');
    expect(image).toContain('height="76"');
    expect(html.match(/<img\b/g)).toHaveLength(1);
  });

  it("sin fotos no hay imagen: queda la inicial", () => {
    const html = view("ana@example.com", { kind: "results", assets: [asset({ photos: [] })], incomplete: false });

    expect(html).not.toContain("<img");
  });

  it("el estado activo sale como «Activo»", () => {
    const html = view("ana@example.com", { kind: "results", assets: [asset()], incomplete: false });

    expect(html).toContain(">Activo<");
  });

  it("el título largo no desborda: se parte y se recorta a dos líneas", () => {
    const html = view("ana@example.com", { kind: "results", assets: [asset({ title: "x".repeat(200) })], incomplete: false });
    const title = html.match(/<p\b[^>]*>(?:(?!<\/p>).)*<bdi>/s)?.[0] ?? "";

    expect(classesOf(title)).toEqual(expect.arrayContaining(["line-clamp-2", "wrap-anywhere"]));
  });

  it("el título entra como texto: nunca como marcado", () => {
    const html = view("ana@example.com", { kind: "results", assets: [asset({ title: '<img src=x onerror="y()">' })], incomplete: false });

    expect(html).not.toContain("<img src=x");
    expect(html).toContain("&lt;img src=x");
  });

  it("con más de los que caben, la región de estado avisa y la lista sigue", () => {
    const html = view("ana@example.com", { kind: "results", assets: [asset(), asset()], incomplete: true });

    expect(html).toMatch(/role="status"[^>]*>Se muestran los 2 bienes más recientes\. La cuenta tiene más\.<\/div>/);
    expect(html.match(/<li\b/g)).toHaveLength(2);
  });

  it("error: el mensaje del motivo y «Reintentar» como botón principal, sin lista ni datos", () => {
    const html = view("ana@example.com", { kind: "error", failure: "server" });
    const button = html.match(/<button\b[^>]*>.*?<\/button>/s)?.[0] ?? "";

    expect(html).toMatch(/role="status"[^>]*>Ha habido un problema en el servidor\.<\/div>/);
    expect(html).not.toContain("<ul");
    expect(button).toContain("Reintentar");
    expect(button).toMatch(/type="button"/);
    expect(classesOf(button)).toEqual(expect.arrayContaining(["btn", "btn-primary"]));
  });

  it("la región que recibe el foco tras «Reintentar» es enfocable por código y no por teclado", () => {
    const html = view("ana@example.com", LOADING);

    expect(html).toMatch(/<div[^>]*tabindex="-1"[^>]*>/);
  });

  it("sin error no hay botón", () => {
    for (const state of [LOADING, { kind: "empty" }, { kind: "results", assets: [asset()], incomplete: true }] as OwnAssetsView[]) {
      expect(view("ana@example.com", state)).not.toContain("<button");
    }
  });
});
