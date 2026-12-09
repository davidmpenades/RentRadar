import { describe, expect, it } from "vitest";

import type { Rect } from "./centering";
import { listBelowField, OPTION_HEIGHT_PX, MAX_VISIBLE_OPTIONS } from "./listBox";

const rect = (left: number, top: number, right: number, bottom: number): Rect => ({ left, top, right, bottom });

// Cabecera de estado y cita al pie, medidas aparte: aquí un valor redondo
const CHROME = 60;
const field = rect(16, 400, 359, 448);

describe("listBelowField: la lista bajo el campo, sin mapa", () => {
  it("empieza 4 px por debajo del campo y ocupa su ancho", () => {
    const box = listBelowField({ field, viewportBottom: 667, chromeHeight: CHROME });
    expect(box.top).toBe(452);
    expect(box.left).toBe(16);
    expect(box.right).toBe(359);
  });

  it("acaba 8 px por encima del borde de abajo de la pantalla", () => {
    const box = listBelowField({ field, viewportBottom: 667, chromeHeight: CHROME });
    expect(box.top + box.maxHeight).toBe(659);
    expect(box.maxHeight).toBe(207);
  });

  it("deja a las opciones lo que sobra tras la cabecera y la cita", () => {
    const box = listBelowField({ field, viewportBottom: 667, chromeHeight: CHROME });
    expect(box.optionsMaxHeight).toBe(207 - CHROME);
  });

  it("nunca enseña más de 5 opciones", () => {
    const box = listBelowField({ field, viewportBottom: 2000, chromeHeight: CHROME });
    expect(box.optionsMaxHeight).toBe(MAX_VISIBLE_OPTIONS * OPTION_HEIGHT_PX);
  });

  it("no da alturas negativas si el campo queda pegado al borde de abajo", () => {
    const box = listBelowField({ field: rect(16, 600, 359, 648), viewportBottom: 667, chromeHeight: CHROME });
    expect(box.maxHeight).toBe(7);
    expect(box.optionsMaxHeight).toBe(0);
    const below = listBelowField({ field: rect(16, 700, 359, 748), viewportBottom: 667, chromeHeight: CHROME });
    expect(below.maxHeight).toBe(0);
    expect(below.optionsMaxHeight).toBe(0);
  });

  it("con la página desplazada sigue pegada al campo: sale de su rectángulo en ese momento", () => {
    const scrolled = rect(16, 300, 359, 348);
    const before = listBelowField({ field, viewportBottom: 667, chromeHeight: CHROME });
    const after = listBelowField({ field: scrolled, viewportBottom: 667, chromeHeight: CHROME });
    expect(after.top).toBe(before.top - 100);
    expect(after.left).toBe(before.left);
  });

  it("con el teclado del móvil, el borde de abajo es el de la pantalla visible", () => {
    const withKeyboard = listBelowField({ field, viewportBottom: 400, chromeHeight: CHROME });
    expect(withKeyboard.maxHeight).toBe(0);
    const tall = listBelowField({ field: rect(16, 100, 359, 148), viewportBottom: 400, chromeHeight: CHROME });
    expect(tall.top + tall.maxHeight).toBe(392);
  });
});
