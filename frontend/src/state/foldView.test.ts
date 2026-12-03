import { describe, expect, it } from "vitest";

import { clearFilters, type FilterState } from "../search/filters";
import { foldReducer, type FoldState } from "./foldState";
import { barView } from "./foldView";

const OPEN: FoldState = { barFolded: false, panelFolded: false, covered: false };
const FOLDED: FoldState = { barFolded: true, panelFolded: false, covered: false };
const NO_FILTERS = clearFilters();
const withCategory: FilterState = { category: "kayak", text: "" };
const withText: FilterState = { category: null, text: "bici" };

describe("barView: qué se monta", () => {
  it("con la barra desplegada se montan la barra y su círculo", () => {
    expect(barView(OPEN, NO_FILTERS, false)).toMatchObject({ barMounted: true, buttonMounted: true });
  });

  it("con la barra plegada solo queda su círculo", () => {
    expect(barView(FOLDED, NO_FILTERS, false)).toMatchObject({ barMounted: false, buttonMounted: true });
  });

  it.each([
    { what: "desplegada", fold: OPEN },
    { what: "plegada", fold: FOLDED },
  ])("con el estilo fallido y la barra $what no se monta ni la barra ni el círculo", ({ fold }) => {
    expect(barView(fold, NO_FILTERS, true)).toMatchObject({ barMounted: false, buttonMounted: false });
  });

  it("el panel plegado o desplegado no cambia lo que se monta de la barra", () => {
    const panelFolded: FoldState = { ...OPEN, panelFolded: true };
    expect(barView(panelFolded, NO_FILTERS, false)).toEqual(barView(OPEN, NO_FILTERS, false));
  });
});

describe("barView: filtros aplicados", () => {
  it.each([
    { what: "una categoría", filters: withCategory, expected: true },
    { what: "un texto", filters: withText, expected: true },
    { what: "categoría y texto", filters: { category: "kayak", text: "bici" }, expected: true },
    { what: "nada", filters: NO_FILTERS, expected: false },
    { what: "un texto de solo espacios", filters: { category: null, text: "   " }, expected: false },
    { what: "un texto de solo caracteres de control", filters: { category: null, text: "\u0007\u0007" }, expected: false },
  ])("con $what, filtersApplied es $expected", ({ filters, expected }) => {
    expect(barView(FOLDED, filters, false).filtersApplied).toBe(expected);
  });

  it("no depende de si la barra está plegada: plegarla no cambia lo aplicado", () => {
    for (const [filters, expected] of [[NO_FILTERS, false], [withCategory, true], [withText, true]] as const) {
      expect(barView(OPEN, filters, false).filtersApplied, "desplegada").toBe(expected);
      expect(barView(FOLDED, filters, false).filtersApplied, "plegada").toBe(expected);
    }
  });

  it("plegar y desplegar la barra varias veces deja los filtros tal cual", () => {
    const filters = Object.freeze({ category: "kayak", text: "  bici  " });
    let fold = OPEN;
    for (let press = 0; press < 5; press++) {
      fold = foldReducer(fold, { type: "toggleBar" });
      expect(barView(fold, filters, false).filtersApplied).toBe(true);
    }
    expect(filters).toEqual({ category: "kayak", text: "  bici  " });
  });
});
