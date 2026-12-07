import { describe, expect, it } from "vitest";

import type { Rect } from "./centering";
import { listBox, OPTION_HEIGHT_PX, type ListBoxInput } from "./listBox";

const rect = (left: number, top: number, right: number, bottom: number): Rect => ({ left, top, right, bottom });

// Cabecera de estado y cita al pie, medidas aparte: aquí un valor redondo
const CHROME = 60;

const wholeOptions = (box: { optionsMaxHeight: number }) => Math.floor(box.optionsMaxHeight / OPTION_HEIGHT_PX);

describe("listBox: fórmulas con rectángulos sencillos", () => {
  const narrow: ListBoxInput = {
    layout: "narrow",
    zone: rect(0, 200, 400, 700),
    attribution: rect(50, 204, 214, 224),
    zoom: rect(346, 230, 390, 318),
    field: rect(10, 150, 390, 198),
    resultsCircle: null,
    chromeHeight: CHROME,
  };

  it("por debajo de 900 px sale bajo la atribución, a la derecha del círculo «Filtros» y a la izquierda del zoom", () => {
    const box = listBox(narrow);
    expect(box.top).toBe(228);
    expect(box.left).toBe(48);
    expect(box.right).toBe(338);
  });

  it("sin atribución empieza 24 px por debajo de la zona", () => {
    expect(listBox({ ...narrow, attribution: null }).top).toBe(224);
  });

  it("sin zoom llega a 8 px del borde derecho de la zona", () => {
    expect(listBox({ ...narrow, zoom: null }).right).toBe(392);
  });

  it("acaba 8 px por encima del borde de abajo de la zona", () => {
    const box = listBox(narrow);
    expect(box.maxHeight).toBe(700 - 8 - 228);
  });

  it("5 opciones como máximo, aunque quepan más", () => {
    const box = listBox(narrow);
    expect(box.optionsMaxHeight).toBe(5 * OPTION_HEIGHT_PX);
    expect(wholeOptions(box)).toBe(5);
  });

  it("desde 900 px sale bajo el campo y con su anchura", () => {
    const box = listBox({ ...narrow, layout: "wide", field: rect(16, 124, 384, 172), zone: rect(0, 176, 1280, 800) });
    expect(box.top).toBe(176);
    expect(box.left).toBe(16);
    expect(box.right).toBe(384);
  });

  it("si el círculo «Resultados» se solapa en horizontal, la lista acaba 8 px sobre él", () => {
    const withCircle = listBox({ ...narrow, resultsCircle: rect(178, 400, 222, 444) });
    expect(withCircle.maxHeight).toBe(400 - 8 - 228);
  });

  it("si el círculo no se solapa en horizontal, no cuenta", () => {
    const apart = listBox({ ...narrow, resultsCircle: rect(340, 400, 384, 444), zoom: null, zone: rect(0, 200, 330, 700) });
    expect(apart.maxHeight).toBe(700 - 8 - 228);
  });

  it("las opciones a la vista son las enteras que caben tras la cabecera y el pie", () => {
    // 228 → 400 − 8 = 392: 164 px de alto; 164 − 60 = 104 px de opciones: 2 enteras
    const box = listBox({ ...narrow, resultsCircle: rect(178, 400, 222, 444) });
    expect(box.optionsMaxHeight).toBe(104);
    expect(wholeOptions(box)).toBe(2);
  });

  it("si no queda sitio, la altura es 0 y nunca negativa", () => {
    const box = listBox({ ...narrow, resultsCircle: rect(178, 230, 222, 274) });
    expect(box.maxHeight).toBe(0);
    expect(box.optionsMaxHeight).toBe(0);
    expect(wholeOptions(box)).toBe(0);
  });
});

// Geometría de la 020 con la barra recalculada: 160 px por debajo de 900 px y 120 px desde 900 px, más 56 de cabecera
function viewport(width: number, height: number, panelOpen: boolean): ListBoxInput {
  const wide = width >= 900;
  const zoneTop = 56 + (wide ? 120 : 160);
  const zone = rect(0, zoneTop, width, height);
  // Desde 900 px la atribución queda a la derecha de la columna de 400 px
  const attribution = wide ? rect(410, zoneTop + 4, 574, zoneTop + 24) : rect(50, zoneTop + 4, 214, zoneTop + 24);
  const zoom = rect(width - 54, zoneTop + 30, width - 10, zoneTop + 118);
  if (wide) {
    return {
      layout: "wide",
      zone,
      attribution,
      zoom,
      field: rect(16, 124, 384, 172),
      resultsCircle: rect(panelOpen ? 378 : 0, zoneTop + 290, panelOpen ? 422 : 44, zoneTop + 334),
      chromeHeight: CHROME,
    };
  }
  const panelTop = panelOpen ? Math.max(zoneTop + 60, height - 267) : height;
  const circleTop = panelOpen ? panelTop - 22 : height - 52;
  return {
    layout: "narrow",
    zone,
    attribution,
    zoom,
    field: rect(10, zoneTop - 52, width - 10, zoneTop - 4),
    resultsCircle: rect(width / 2 - 22, circleTop, width / 2 + 22, circleTop + 44),
    chromeHeight: CHROME,
  };
}

describe("listBox: los cinco anchos con el panel desplegado y plegado", () => {
  const sizes = [
    [375, 667],
    [667, 375],
    [1280, 800],
    [899, 574],
    [900, 574],
  ] as const;

  it.each(sizes.flatMap(([width, height]) => [true, false].map((open) => ({ width, height, open }))))(
    "$width × $height, panel desplegado: $open",
    ({ width, height, open }) => {
      const input = viewport(width, height, open);
      const box = listBox(input);
      const list = rect(box.left, box.top, box.right, box.top + box.maxHeight);
      const overlaps = (other: Rect | null) =>
        other !== null && list.left < other.right && list.right > other.left && list.top < other.bottom && list.bottom > other.top;

      expect(box.maxHeight).toBeGreaterThanOrEqual(0);
      expect(box.optionsMaxHeight).toBeGreaterThanOrEqual(0);
      expect(wholeOptions(box)).toBeLessThanOrEqual(5);
      expect(box.right).toBeGreaterThan(box.left);
      expect(overlaps(input.attribution)).toBe(false);
      expect(overlaps(input.zoom)).toBe(false);
      expect(overlaps(input.resultsCircle)).toBe(false);
      expect(list.bottom).toBeLessThanOrEqual(input.zone.bottom);
    },
  );
});
