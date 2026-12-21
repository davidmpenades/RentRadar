import { describe, expect, it } from "vitest";

import { shouldLoopPin, type PinSignals } from "./pinDecision";

const ALL_MET: PinSignals = { wide: true, finePointer: true, reducedMotion: false, scrollEffect: true };
const KEYS = Object.keys(ALL_MET) as (keyof PinSignals)[];

// Las 16 combinaciones de las cuatro señales
const combinations = Array.from({ length: 16 }, (_, bits): PinSignals => {
  const flags = KEYS.map((_key, index) => (bits >> index) % 2 === 1);
  return Object.fromEntries(KEYS.map((key, index) => [key, flags[index]])) as PinSignals;
});

describe("shouldLoopPin", () => {
  it("solo es verdadero con las cuatro condiciones a la vez", () => {
    const looping = combinations.filter((signals) => shouldLoopPin(signals));
    expect(looping).toEqual([ALL_MET]);
  });

  it.each(KEYS)("se apaga si falla únicamente la señal %s", (key) => {
    expect(shouldLoopPin({ ...ALL_MET, [key]: !ALL_MET[key] })).toBe(false);
  });
});
