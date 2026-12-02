import { createElement, type ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { classesOf } from "../testing/classesOf";
import { FoldButton, type FoldButtonProps } from "./FoldButton";

const noop = () => {};
const BASE: FoldButtonProps = { piece: "bar", folded: false, layout: "narrow", filtersApplied: false, onToggle: noop };

const render = (overrides: Partial<FoldButtonProps> = {}) =>
  renderToStaticMarkup(createElement(FoldButton, { ...BASE, ...overrides }));
const buttonTag = (html: string) => html.match(/<button\b[^>]*>/)?.[0] ?? "";
const attr = (tag: string, name: string) => new RegExp(`\\s${name}="([^"]*)"`).exec(tag)?.[1];
const textOf = (html: string) => html.replace(/<[^>]*>/g, "");
const NAMES = { bar: "Filtros", panel: "Resultados" } as const;

describe("FoldButton: aria-expanded y nombre", () => {
  it.each([
    { label: "la barra desplegada", overrides: { piece: "bar", folded: false }, expected: "true" },
    { label: "la barra plegada", overrides: { piece: "bar", folded: true }, expected: "false" },
    { label: "el panel desplegado", overrides: { piece: "panel", folded: false }, expected: "true" },
    { label: "el panel plegado", overrides: { piece: "panel", folded: true }, expected: "false" },
  ] as const)("con $label, aria-expanded vale $expected", ({ overrides, expected }) => {
    expect(attr(buttonTag(render(overrides)), "aria-expanded")).toBe(expected);
  });

  it("en cada combinación de estados de las dos piezas, cada círculo dice su propio estado", () => {
    for (const barFolded of [false, true]) {
      for (const panelFolded of [false, true]) {
        const bar = buttonTag(render({ piece: "bar", folded: barFolded }));
        const panel = buttonTag(render({ piece: "panel", folded: panelFolded }));
        expect(attr(bar, "aria-expanded"), `barra ${barFolded}, panel ${panelFolded}`).toBe(String(!barFolded));
        expect(attr(panel, "aria-expanded"), `barra ${barFolded}, panel ${panelFolded}`).toBe(String(!panelFolded));
      }
    }
  });

  it.each(["bar", "panel"] as const)("el nombre de %s es fijo y no cambia con el estado, la disposición ni los filtros", (piece) => {
    for (const folded of [false, true]) {
      for (const layout of ["narrow", "wide"] as const) {
        for (const filtersApplied of [false, true]) {
          const tag = buttonTag(render({ piece, folded, layout, filtersApplied }));
          expect(attr(tag, "aria-label"), `${piece} ${folded} ${layout} ${filtersApplied}`).toBe(NAMES[piece]);
        }
      }
    }
  });

  it("los dos nombres son distintos entre sí", () => {
    expect(attr(buttonTag(render({ piece: "bar" })), "aria-label")).not.toBe(
      attr(buttonTag(render({ piece: "panel" })), "aria-label"),
    );
  });

  it("es un botón nativo de tipo button, sin desactivar, para que Intro y Espacio lo pulsen", () => {
    const html = render();
    expect(html.startsWith("<button")).toBe(true);
    expect(html.match(/<button\b/g)).toHaveLength(1);
    const tag = buttonTag(html);
    expect(attr(tag, "type")).toBe("button");
    expect(tag).not.toMatch(/\sdisabled\b/);
    expect(tag).not.toMatch(/\stabindex=/);
  });

  it("el nombre no sale de texto visible y el chevron queda fuera del árbol de accesibilidad", () => {
    const html = render();
    expect(textOf(html)).toBe("");
    const svg = html.match(/<svg\b[^>]*>/)?.[0] ?? "";
    expect(svg).not.toBe("");
    expect(attr(svg, "aria-hidden")).toBe("true");
    expect(attr(svg, "focusable")).toBe("false");
  });

  it("lleva las clases que fold.css dimensiona: botón de 44 px, círculo de 28 px y chevron", () => {
    const html = render();
    expect(classesOf(buttonTag(html))).toContain("fold-button");
    expect(html).toMatch(/<span\b[^>]*class="[^"]*\bfold-circle\b/);
    expect(html).toMatch(/<svg\b[^>]*class="[^"]*\bfold-chevron\b/);
  });

  it("pulsarlo llama una vez a onToggle", () => {
    const onToggle = vi.fn();
    const element = FoldButton({ ...BASE, onToggle }) as ReactElement<{ onClick: () => void }>;
    expect(element.type).toBe("button");
    element.props.onClick();
    expect(onToggle).toHaveBeenCalledTimes(1);
  });
});

describe("FoldButton: sentido del chevron", () => {
  it.each([
    { label: "barra desplegada", overrides: { piece: "bar", folded: false }, direction: "up" },
    { label: "barra plegada", overrides: { piece: "bar", folded: true }, direction: "down" },
  ] as const)("$label: apunta hacia $direction en las dos disposiciones", ({ overrides, direction }) => {
    for (const layout of ["narrow", "wide"] as const) {
      expect(attr(buttonTag(render({ ...overrides, layout })), "data-direction"), layout).toBe(direction);
    }
  });

  it.each([
    { label: "panel desplegado por debajo de 900 px", overrides: { folded: false, layout: "narrow" }, direction: "down" },
    { label: "panel plegado por debajo de 900 px", overrides: { folded: true, layout: "narrow" }, direction: "up" },
    { label: "panel desplegado desde 900 px", overrides: { folded: false, layout: "wide" }, direction: "left" },
    { label: "panel plegado desde 900 px", overrides: { folded: true, layout: "wide" }, direction: "right" },
  ] as const)("$label: apunta hacia $direction", ({ overrides, direction }) => {
    expect(attr(buttonTag(render({ piece: "panel", ...overrides })), "data-direction")).toBe(direction);
  });

  it("el chevron de la barra no depende de los filtros", () => {
    for (const folded of [false, true]) {
      const withFilters = attr(buttonTag(render({ folded, filtersApplied: true })), "data-direction");
      expect(withFilters).toBeDefined();
      expect(withFilters).toBe(attr(buttonTag(render({ folded, filtersApplied: false })), "data-direction"));
    }
  });
});

describe("FoldButton: punto y descripción de filtros aplicados", () => {
  const DESCRIPTION = "Hay filtros aplicados";
  const describedText = (html: string) => {
    const id = attr(buttonTag(html), "aria-describedby");
    if (!id) return undefined;
    return new RegExp(`id="${id}"[^>]*>([^<]*)<`).exec(html)?.[1];
  };

  it("con la barra plegada y filtros aplicados hay punto y la descripción lo dice", () => {
    const html = render({ piece: "bar", folded: true, filtersApplied: true });
    expect(html).toMatch(/<span\b[^>]*class="[^"]*\bfold-dot\b/);
    expect(describedText(html)).toBe(DESCRIPTION);
  });

  it("el punto no cambia el nombre accesible", () => {
    const html = render({ piece: "bar", folded: true, filtersApplied: true });
    expect(attr(buttonTag(html), "aria-label")).toBe("Filtros");
  });

  it("el punto es decorativo y la información va en la descripción, no solo en el color", () => {
    const html = render({ piece: "bar", folded: true, filtersApplied: true });
    const dot = html.match(/<span\b[^>]*\bfold-dot\b[^>]*>/)?.[0] ?? "";
    expect(attr(dot, "aria-hidden")).toBe("true");
    expect(describedText(html)).toBeTruthy();
  });

  it("con la barra plegada y sin filtros no hay punto ni descripción", () => {
    const html = render({ piece: "bar", folded: true, filtersApplied: false });
    expect(html).not.toContain("fold-dot");
    expect(attr(buttonTag(html), "aria-describedby")).toBeUndefined();
    expect(html).not.toContain(DESCRIPTION);
  });

  it("con la barra desplegada, aunque haya filtros, no hay punto ni descripción", () => {
    const html = render({ piece: "bar", folded: false, filtersApplied: true });
    expect(html).not.toContain("fold-dot");
    expect(attr(buttonTag(html), "aria-describedby")).toBeUndefined();
    expect(html).not.toContain(DESCRIPTION);
  });

  it.each([false, true])("el círculo del panel (plegado: %s) nunca lleva punto ni descripción", (folded) => {
    const html = render({ piece: "panel", folded, filtersApplied: true });
    expect(html).not.toContain("fold-dot");
    expect(attr(buttonTag(html), "aria-describedby")).toBeUndefined();
    expect(html).not.toContain(DESCRIPTION);
  });
});

describe("FoldButton: pieza y disposición", () => {
  it.each(["bar", "panel"] as const)("marca la pieza %s en data-piece para que fold.css la coloque", (piece) => {
    expect(attr(buttonTag(render({ piece })), "data-piece")).toBe(piece);
  });

  it("el círculo de la barra no necesita la disposición: su sentido solo depende de si está plegada", () => {
    const withoutLayout = (folded: boolean) =>
      renderToStaticMarkup(createElement(FoldButton, { piece: "bar", folded, filtersApplied: false, onToggle: noop }));
    expect(attr(buttonTag(withoutLayout(false)), "data-direction")).toBe("up");
    expect(attr(buttonTag(withoutLayout(true)), "data-direction")).toBe("down");
  });
});
