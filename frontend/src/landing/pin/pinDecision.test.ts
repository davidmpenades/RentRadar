import { describe, expect, it } from "vitest";

import { saveDataOf, shouldLoadPin3d, type PinSignals } from "./pinDecision";

const ALL_MET: PinSignals = { wide: true, finePointer: true, reducedMotion: false, saveData: false, scrollEffect: true };
const KEYS = Object.keys(ALL_MET) as (keyof PinSignals)[];

// Las 32 combinaciones de las cinco señales
const combinations = Array.from({ length: 32 }, (_, bits): PinSignals => {
  const flags = KEYS.map((_key, index) => (bits >> index) % 2 === 1);
  return Object.fromEntries(KEYS.map((key, index) => [key, flags[index]])) as PinSignals;
});

describe("shouldLoadPin3d", () => {
  it("solo es verdadero con las cinco condiciones a la vez", () => {
    const loading = combinations.filter((signals) => shouldLoadPin3d(signals));
    expect(loading).toEqual([ALL_MET]);
  });

  it.each(KEYS)("se apaga si falla únicamente la señal %s", (key) => {
    expect(shouldLoadPin3d({ ...ALL_MET, [key]: !ALL_MET[key] })).toBe(false);
  });
});

describe("saveDataOf", () => {
  const navigatorWith = (connection?: unknown) => ({ connection }) as unknown as Navigator;

  it("trata como desactivado un navegador que no expone connection", () => {
    expect(saveDataOf(navigatorWith())).toBe(false);
    expect(saveDataOf({} as Navigator)).toBe(false);
  });

  it("trata como desactivado una connection sin saveData", () => {
    expect(saveDataOf(navigatorWith({}))).toBe(false);
  });

  it("lee el valor de saveData", () => {
    expect(saveDataOf(navigatorWith({ saveData: true }))).toBe(true);
    expect(saveDataOf(navigatorWith({ saveData: false }))).toBe(false);
  });

  it("solo acepta el booleano verdadero", () => {
    expect(saveDataOf(navigatorWith({ saveData: "true" }))).toBe(false);
    expect(saveDataOf(navigatorWith({ saveData: 1 }))).toBe(false);
  });
});
