import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { publishConfirmation } from "./publishConfirmation";

describe("el texto de la confirmación de publicar", () => {
  it("avisa siempre de que la ubicación y el radio quedan fijos", () => {
    for (const isCenter of [true, false]) {
      const { warning } = publishConfirmation(isCenter);

      expect(warning).toBe(es.ownAsset.publish.confirm.warning);
      expect(warning).toContain("ubicación");
      expect(warning).toContain("radio");
    }
  });

  it("si el punto es el centro del municipio, lo dice", () => {
    expect(publishConfirmation(true).point).toBe(es.ownAsset.publish.confirm.pointCenter);
    expect(publishConfirmation(true).point).toContain("centro de tu municipio");
  });

  it("si el punto se afinó en el mapa, dice eso y no habla del centro", () => {
    expect(publishConfirmation(false).point).toBe(es.ownAsset.publish.confirm.pointRefined);
    expect(publishConfirmation(false).point).not.toContain("centro");
  });

  it("los dos textos del punto son distintos", () => {
    expect(publishConfirmation(true).point).not.toBe(publishConfirmation(false).point);
  });
});
