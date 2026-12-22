import { describe, expect, it } from "vitest";

import { INITIAL_LOCATION, locationReducer, type LocationAction, type LocationState } from "./locationState";

const MADRID = { ine_code: "28079", name: "Madrid", province: "Madrid", latitude: 40.4168, longitude: -3.7038, area_hectares: 60_000 };
const SOTO = { ine_code: "28144", name: "Soto", province: "Madrid", latitude: 40.75, longitude: -3.8, area_hectares: 4_000 };

const run = (...actions: LocationAction[]): LocationState => actions.reduce(locationReducer, INITIAL_LOCATION);

describe("la ubicación del alta", () => {
  it("sin municipio no hay punto", () => {
    expect(INITIAL_LOCATION).toMatchObject({ municipality: null, point: null, mapFailed: false });
    expect(run({ type: "pinned", point: { latitude: 40, longitude: -3 } }).point).toBeNull();
  });

  it("al elegir el municipio el punto es su centro: no hace falta tocar el mapa", () => {
    const state = run({ type: "chosen", municipality: MADRID });

    expect(state.point).toEqual({ latitude: 40.4168, longitude: -3.7038 });
    expect(state.municipality).toBe(MADRID);
  });

  it("el mapa solo afina el punto, redondeado a seis decimales, y cada vez se anuncia", () => {
    const once = run({ type: "chosen", municipality: MADRID }, { type: "pinned", point: { latitude: 40.12345649, longitude: -3.98765451 } });

    expect(once.point).toEqual({ latitude: 40.123456, longitude: -3.987655 });
    expect(once.pins).toBe(1);
    expect(locationReducer(once, { type: "pinned", point: once.point! }).pins).toBe(2);
  });

  it("otro municipio devuelve el punto a su centro", () => {
    const state = run(
      { type: "chosen", municipality: MADRID },
      { type: "pinned", point: { latitude: 40.1, longitude: -3.1 } },
      { type: "chosen", municipality: SOTO },
    );

    expect(state.point).toEqual({ latitude: 40.75, longitude: -3.8 });
    expect(state.pins).toBe(0);
  });

  it("al cambiar el texto del municipio el punto anterior deja de valer", () => {
    const state = run({ type: "chosen", municipality: MADRID }, { type: "cleared" });

    expect(state).toMatchObject({ municipality: null, point: null });
  });

  it("sin mapa se conserva el punto elegido", () => {
    const state = run({ type: "chosen", municipality: MADRID }, { type: "mapFailed" });

    expect(state).toMatchObject({ mapFailed: true, point: { latitude: 40.4168, longitude: -3.7038 } });
  });
});
