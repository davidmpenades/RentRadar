import { describe, expect, it } from "vitest";

import { pinTilt, POINTER_RANGE, SWAY_X, SWAY_Z } from "./pinTilt";

const CENTER = { x: 0, y: 0 };
const SAMPLES = Array.from({ length: 400 }, (_, index) => index * 0.37);

describe("pinTilt", () => {
  it("empieza en reposo, como la imagen, con el puntero en el centro", () => {
    expect(pinTilt(0, CENTER)).toEqual({ x: 0, z: 0 });
  });

  it("sin puntero solo se balancea, dentro de su amplitud", () => {
    for (const time of SAMPLES) {
      const { x, z } = pinTilt(time, CENTER);
      expect(Math.abs(x)).toBeLessThanOrEqual(SWAY_X + 1e-9);
      expect(Math.abs(z)).toBeLessThanOrEqual(SWAY_Z + 1e-9);
    }
  });

  it("el balanceo llega a inclinar el pin en los dos sentidos", () => {
    const zs = SAMPLES.map((time) => pinTilt(time, CENTER).z);
    expect(Math.max(...zs)).toBeGreaterThan(SWAY_Z / 2);
    expect(Math.min(...zs)).toBeLessThan(-SWAY_Z / 2);
  });

  it("la cabeza sigue al puntero: a la derecha se inclina a la derecha y abajo hacia quien mira", () => {
    expect(pinTilt(0, { x: 1, y: 0 }).z).toBeCloseTo(-POINTER_RANGE);
    expect(pinTilt(0, { x: -1, y: 0 }).z).toBeCloseTo(POINTER_RANGE);
    expect(pinTilt(0, { x: 0, y: 1 }).x).toBeCloseTo(POINTER_RANGE);
    expect(pinTilt(0, { x: 0, y: -1 }).x).toBeCloseTo(-POINTER_RANGE);
  });

  it("un puntero fuera del lienzo no pasa del tope", () => {
    expect(pinTilt(0, { x: 50, y: -50 })).toEqual(pinTilt(0, { x: 1, y: -1 }));
  });
});
