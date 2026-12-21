import { describe, expect, it } from "vitest";

import coverCss from "../../styles/cover.css?raw";
import { FLOAT_PERIOD_SECONDS, FLOAT_RISE_PERCENT, pinRise } from "./pinFloat";

describe("pinRise", () => {
  it("empieza abajo, como la imagen en reposo, sube hasta la mitad del ciclo y vuelve abajo", () => {
    expect(pinRise(0)).toBeCloseTo(0);
    expect(pinRise(FLOAT_PERIOD_SECONDS / 2)).toBeCloseTo(1);
    expect(pinRise(FLOAT_PERIOD_SECONDS)).toBeCloseTo(0);
  });

  it("se repite cada ciclo y nunca sale del recorrido", () => {
    for (let time = 0; time < 30; time += 0.17) {
      expect(pinRise(time)).toBeGreaterThanOrEqual(-1e-9);
      expect(pinRise(time)).toBeLessThanOrEqual(1 + 1e-9);
      expect(pinRise(time + FLOAT_PERIOD_SECONDS)).toBeCloseTo(pinRise(time));
    }
  });

  it("sube en la primera mitad del ciclo y baja en la segunda", () => {
    const half = FLOAT_PERIOD_SECONDS / 2;
    for (let step = 1; step < 10; step++) {
      const fraction = (step / 10) * half;
      expect(pinRise(fraction)).toBeGreaterThan(pinRise(fraction - 0.1 * half));
      expect(pinRise(half + fraction)).toBeLessThan(pinRise(half + fraction - 0.1 * half));
    }
  });
});

describe("cover.css", () => {
  it("anima el pin y las ondas con el mismo ciclo y el mismo recorrido que la escena 3D", () => {
    expect(coverCss).toContain(`${FLOAT_PERIOD_SECONDS}s`);
    expect(coverCss).toContain(`translateY(-${FLOAT_RISE_PERCENT}%)`);
  });
});
