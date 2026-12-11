import { describe, expect, it } from "vitest";

import type { AssetDetail } from "../api/assetDetail";
import { es } from "../i18n/es";
import { closeFocusTarget, detailStatusText, detailView, NOT_FOUND_VIEW, LOADING_VIEW } from "./detailState";

const DETAIL: AssetDetail = {
  title: "Piscina",
  category_slug: "pool",
  category_name: "Piscina",
  description: "Con césped",
  price: "25.50",
  currency: "EUR",
  price_unit: "hour",
  privacy_radius: 2000,
  photos: [],
};

describe("detailView", () => {
  it("una ficha cargada es la vista cargada, con sus datos", () => {
    expect(detailView({ status: "loaded", detail: DETAIL })).toEqual({ kind: "loaded", detail: DETAIL });
  });

  it("un 404 es «no disponible»", () => {
    expect(detailView({ status: "notFound" })).toEqual({ kind: "notFound" });
  });

  it.each(["network", "timeout", "server", "throttled", "invalid"] as const)(
    "el fallo %s es un error con su causa",
    (reason) => {
      expect(detailView({ status: "failed", reason })).toEqual({ kind: "error", failure: reason });
    },
  );

  it("las vistas fijas son la de carga y la de no disponible", () => {
    expect(LOADING_VIEW).toEqual({ kind: "loading" });
    expect(NOT_FOUND_VIEW).toEqual({ kind: "notFound" });
  });
});

describe("detailStatusText", () => {
  it("anuncia la carga y la ausencia del bien", () => {
    expect(detailStatusText({ kind: "loading" })).toBe("Cargando el bien…");
    expect(detailStatusText({ kind: "notFound" })).toBe("Este bien no está disponible.");
  });

  it("no anuncia nada con la ficha cargada", () => {
    expect(detailStatusText({ kind: "loaded", detail: DETAIL })).toBe("");
  });

  it.each([
    ["network", "No hay conexión. Comprueba tu red y vuelve a intentarlo."],
    ["timeout", "El servidor tarda demasiado en responder."],
    ["server", "Ha habido un problema en el servidor."],
    ["throttled", "Demasiadas peticiones seguidas. Espera un momento y vuelve a intentarlo."],
    ["invalid", "No se ha podido leer el bien."],
    ["unexpected", "Ha ocurrido un error inesperado. Vuelve a intentarlo."],
  ] as const)("el error %s tiene su mensaje, sin datos técnicos", (failure, text) => {
    expect(detailStatusText({ kind: "error", failure })).toBe(text);
    expect(es.detail.errors[failure]).toBe(text);
  });
});

describe("closeFocusTarget", () => {
  it("con el control que la abrió todavía en el panel, el foco vuelve a la tarjeta", () => {
    expect(closeFocusTarget("3f0c1f2e-5b7a-4c1d-9e8f-0a1b2c3d4e01", true)).toBe("card");
  });

  it("si la tarjeta ya no está, va a la cabecera del panel", () => {
    expect(closeFocusTarget("3f0c1f2e-5b7a-4c1d-9e8f-0a1b2c3d4e01", false)).toBe("header");
  });

  it("sin control que la abriera (círculo del mapa o enlace directo), va a la cabecera", () => {
    expect(closeFocusTarget(null, false)).toBe("header");
    expect(closeFocusTarget(null, true)).toBe("header");
  });
});
