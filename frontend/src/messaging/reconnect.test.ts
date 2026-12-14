import { describe, expect, it } from "vitest";

import {
  closeAction,
  MAX_DELAY_MS,
  reconnectDelay,
  shouldReconnectNow,
  STABLE_AFTER_MS,
} from "./reconnect";

describe("reconnectDelay", () => {
  it("elige al azar entre 0 y el techo de cada intento, con variación completa", () => {
    expect(reconnectDelay(0, () => 0)).toBe(0);
    expect(reconnectDelay(0, () => 0.999999)).toBe(999);
    expect(reconnectDelay(1, () => 0.5)).toBe(1000);
    expect(reconnectDelay(2, () => 0.5)).toBe(2000);
    expect(reconnectDelay(3, () => 0.999999)).toBe(7999);
  });

  it("crece con los intentos si el azar es el mismo", () => {
    const delays = [0, 1, 2, 3, 4].map((attempt) => reconnectDelay(attempt, () => 0.9));
    expect(delays).toEqual([...delays].sort((a, b) => a - b));
    expect(new Set(delays).size).toBe(delays.length);
  });

  it("no pasa del techo de 30 s, ni con intentos enormes", () => {
    expect(MAX_DELAY_MS).toBe(30_000);
    for (const attempt of [5, 6, 10, 50, 1000]) {
      expect(reconnectDelay(attempt, () => 0.999999)).toBeLessThan(MAX_DELAY_MS);
      expect(reconnectDelay(attempt, () => 0.999999)).toBeGreaterThanOrEqual(29_000);
    }
  });

  it("nunca es negativo ni fraccionario", () => {
    for (let attempt = 0; attempt < 12; attempt++) {
      for (const random of [0, 0.1, 0.5, 0.999999]) {
        const delay = reconnectDelay(attempt, () => random);
        expect(Number.isInteger(delay)).toBe(true);
        expect(delay).toBeGreaterThanOrEqual(0);
      }
    }
  });

  it("un intento negativo o no entero se trata como el primero", () => {
    expect(reconnectDelay(-3, () => 0.5)).toBe(500);
    expect(reconnectDelay(Number.NaN, () => 0.5)).toBe(500);
  });
});

describe("closeAction", () => {
  it.each([4400, 4401, 4403, 4429, 4499, 4450])("no reintenta con %i", (code) => {
    expect(closeAction(code)).toBe("stop");
  });

  it("reintenta enseguida con la vida máxima (4000)", () => {
    expect(closeAction(4000)).toBe("retryNow");
  });

  it.each([1000, 1001, 1006, 1011, 1012, 4399, 4500, 3000, 0])("reintenta con espera con %i", (code) => {
    expect(closeAction(code)).toBe("retry");
  });
});

describe("shouldReconnectNow", () => {
  it("conecta solo con la pestaña visible y con red", () => {
    expect(shouldReconnectNow({ hidden: false, online: true })).toBe(true);
    expect(shouldReconnectNow({ hidden: true, online: true })).toBe(false);
    expect(shouldReconnectNow({ hidden: false, online: false })).toBe(false);
    expect(shouldReconnectNow({ hidden: true, online: false })).toBe(false);
  });
});

describe("STABLE_AFTER_MS", () => {
  it("son 10 s abierto", () => {
    expect(STABLE_AFTER_MS).toBe(10_000);
  });
});
