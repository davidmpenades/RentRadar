import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { assetStatusLabel } from "./conversationState";

describe("assetStatusLabel", () => {
  it("un bien activo o disponible no lleva etiqueta", () => {
    expect(assetStatusLabel("active")).toBeNull();
    expect(assetStatusLabel("available")).toBeNull();
  });

  it("al propietario le dice «Pausado»", () => {
    expect(assetStatusLabel("paused")).toBe(es.messaging.assetStatus.paused);
  });

  it("al interesado le dice «No disponible»", () => {
    expect(assetStatusLabel("unavailable")).toBe(es.messaging.assetStatus.unavailable);
  });
});
