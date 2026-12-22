import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { failureMessage, formErrors } from "./fieldMessages";

// El origen de los códigos es el servicio del backend: si aparece uno nuevo, este test lo pide
const source = Object.values(
  import.meta.glob("../../../backend/apps/assets/services.py", { query: "?raw", import: "default", eager: true }),
)[0] as string;
const block = source.match(/ERROR_CODES = frozenset\(\s*\{([\s\S]*?)\}\s*\)/)?.[1] ?? "";
const codes = [...block.matchAll(/"([a-z_]+)"/g)].map((match) => match[1]!);

const FIELDS = ["category", "title", "description", "price", "price_unit", "privacy_radius", "location"] as const;

describe("los mensajes del alta", () => {
  it("cada código de un campo del formulario tiene su texto", () => {
    expect(codes.length).toBeGreaterThan(30);
    for (const code of codes) {
      const field = [...FIELDS].sort((a, b) => b.length - a.length).find((name) => code.startsWith(`${name}_`));
      if (field === undefined || code === "privacy_radius_locked" || code === "location_locked") continue;
      const { errors } = formErrors({ [field]: [code] });
      expect(errors[field], code).toBeTruthy();
      expect(errors[field], code).not.toBe(es.newAsset.errors.generic);
    }
  });

  it("un código desconocido da el texto genérico en su campo", () => {
    expect(formErrors({ title: ["nuevo"] }).errors.title).toBe(es.newAsset.errors.generic);
  });

  it("un campo desconocido o sin campo va al aviso general, sin repetir el código", () => {
    const result = formErrors({ non_field: ["field_unknown"], otro: ["x"] });

    expect(result).toEqual({ errors: {}, general: es.newAsset.errors.generic });
  });

  it.each([
    ["network", "retry"],
    ["timeout", "retry"],
    ["service_busy", "retry"],
    ["internal_error", "retry"],
    ["invalid_response", "retry"],
    ["unrecognized", "retry"],
    ["payload_too_large", "none"],
    ["forbidden", "none"],
    ["asset_limit_reached", "none"],
    ["not_authenticated", "signIn"],
    ["csrf_failed", "signIn"],
  ] as const)("%s tiene su texto y la acción %s", (code, action) => {
    const message = failureMessage({ code });

    expect(message.text).toBe(es.newAsset.failures[code]);
    expect(message.action).toBe(action);
  });

  it("la espera se dice en segundos", () => {
    expect(failureMessage({ code: "throttled", retryAfterSeconds: 42 })).toEqual({
      text: es.newAsset.failures.throttled.replace("{wait}", "42 s"),
      action: "retry",
    });
  });
});
