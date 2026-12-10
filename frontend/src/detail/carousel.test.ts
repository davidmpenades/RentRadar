import { describe, expect, it } from "vitest";

import {
  photoAlt,
  positionText,
  scrollBehaviorFor,
  slideLabel,
  slidesToLoad,
  stepSlide,
  visibleSlide,
} from "./carousel";

describe("visibleSlide", () => {
  it.each([
    [0, 300, 4, 0],
    [149, 300, 4, 0],
    [150, 300, 4, 1],
    [300, 300, 4, 1],
    [899, 300, 4, 3],
  ])("con scrollLeft %f y ancho %f entre %f fotos es la foto %f", (left, width, count, expected) => {
    expect(visibleSlide(left, width, count)).toBe(expected);
  });

  it("no sale de los límites con un rebote o un desplazamiento negativo", () => {
    expect(visibleSlide(-40, 300, 4)).toBe(0);
    expect(visibleSlide(5000, 300, 4)).toBe(3);
  });

  it("con ancho cero o sin fotos da la primera", () => {
    expect(visibleSlide(100, 0, 4)).toBe(0);
    expect(visibleSlide(100, 300, 0)).toBe(0);
  });
});

describe("stepSlide", () => {
  it("las flechas mueven una foto", () => {
    expect(stepSlide(1, 4, "ArrowRight")).toBe(2);
    expect(stepSlide(2, 4, "ArrowLeft")).toBe(1);
  });

  it("se detiene en los extremos sin dar la vuelta", () => {
    expect(stepSlide(0, 4, "ArrowLeft")).toBe(0);
    expect(stepSlide(3, 4, "ArrowRight")).toBe(3);
  });

  it("otra tecla no hace nada y lo dice con null", () => {
    expect(stepSlide(1, 4, "Enter")).toBeNull();
    expect(stepSlide(1, 4, "ArrowUp")).toBeNull();
  });
});

describe("slidesToLoad", () => {
  it("empieza con la primera y su vecina", () => {
    expect([...slidesToLoad(new Set(), 0, 4)].sort()).toEqual([0, 1]);
  });

  it("añade la visible, la anterior y la siguiente a lo ya cargado", () => {
    expect([...slidesToLoad(new Set([0, 1]), 2, 6)].sort()).toEqual([0, 1, 2, 3]);
  });

  it("no pide fotos que no existen", () => {
    expect([...slidesToLoad(new Set(), 3, 4)].sort()).toEqual([2, 3]);
    expect([...slidesToLoad(new Set(), 0, 1)].sort()).toEqual([0]);
  });

  it("no descarga las lejanas", () => {
    expect(slidesToLoad(new Set(), 0, 10).has(5)).toBe(false);
  });

  it("no modifica el conjunto recibido", () => {
    const loaded = new Set([0]);
    slidesToLoad(loaded, 2, 4);
    expect([...loaded]).toEqual([0]);
  });
});

describe("scrollBehaviorFor", () => {
  it("anima el cambio de foto salvo que la persona pida movimiento reducido", () => {
    expect(scrollBehaviorFor(false)).toBe("smooth");
    expect(scrollBehaviorFor(true)).toBe("instant");
  });
});

describe("textos", () => {
  it("la posición, el nombre de la diapositiva y el texto alternativo cuentan desde 1", () => {
    expect(positionText(2, 4)).toBe("Foto 2 de 4");
    expect(slideLabel(1, 4)).toBe("1 de 4");
    expect(photoAlt(3, 4, "Piscina")).toBe("Foto 3 de 4: Piscina");
  });

  it("un título con llaves no rompe la sustitución", () => {
    expect(photoAlt(1, 2, "{n} {m} $&")).toBe("Foto 1 de 2: {n} {m} $&");
  });
});
