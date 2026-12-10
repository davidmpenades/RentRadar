import { describe, expect, it } from "vitest";

import { nextMenuStep, type MenuEvent, type MenuStep } from "./accountMenu";

const CLOSED_WITHOUT_FOCUS: MenuStep = { open: false, focusButton: false };
const CLOSED_WITH_FOCUS: MenuStep = { open: false, focusButton: true };

describe("nextMenuStep", () => {
  it("el botón abre el menú cerrado y cierra el abierto, sin mover el foco", () => {
    expect(nextMenuStep(false, { type: "toggle" })).toEqual({ open: true, focusButton: false });
    expect(nextMenuStep(true, { type: "toggle" })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it("Escape con el menú abierto lo cierra y devuelve el foco al botón", () => {
    expect(nextMenuStep(true, { type: "escape" })).toEqual(CLOSED_WITH_FOCUS);
  });

  it("Escape con el menú cerrado no hace nada ni roba el foco", () => {
    expect(nextMenuStep(false, { type: "escape" })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it("un clic dentro del menú o del botón no lo cambia", () => {
    expect(nextMenuStep(true, { type: "pointerDown", inside: true })).toEqual({ open: true, focusButton: false });
    expect(nextMenuStep(false, { type: "pointerDown", inside: true })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it("un clic fuera lo cierra sin mover el foco: el clic lleva el foco a donde cae", () => {
    expect(nextMenuStep(true, { type: "pointerDown", inside: false })).toEqual(CLOSED_WITHOUT_FOCUS);
    expect(nextMenuStep(false, { type: "pointerDown", inside: false })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it("sacar el foco hacia fuera con Tab lo cierra sin devolverlo al botón", () => {
    expect(nextMenuStep(true, { type: "focusOut", destination: "outside" })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it.each(["inside", "none"] as const)(
    "el foco que sale hacia %s no cierra: sin destino, un clic en Safari y Firefox de Mac no lo enfoca",
    (destination) => {
      expect(nextMenuStep(true, { type: "focusOut", destination })).toEqual({ open: true, focusButton: false });
    },
  );

  it("activar una opción cierra el menú y devuelve el foco al botón", () => {
    expect(nextMenuStep(true, { type: "optionActivated" })).toEqual(CLOSED_WITH_FOCUS);
  });

  it("un cambio de ancho cierra el menú y solo devuelve el foco si estaba dentro", () => {
    expect(nextMenuStep(true, { type: "resize", focusInside: true })).toEqual(CLOSED_WITH_FOCUS);
    expect(nextMenuStep(true, { type: "resize", focusInside: false })).toEqual(CLOSED_WITHOUT_FOCUS);
    expect(nextMenuStep(false, { type: "resize", focusInside: true })).toEqual(CLOSED_WITHOUT_FOCUS);
  });

  it("nunca pide el foco con el menú cerrado y que seguirá cerrado, salvo al activar una opción", () => {
    const events: MenuEvent[] = [
      { type: "escape" },
      { type: "pointerDown", inside: false },
      { type: "focusOut", destination: "outside" },
      { type: "resize", focusInside: true },
    ];
    for (const event of events) expect(nextMenuStep(false, event).focusButton).toBe(false);
  });
});
