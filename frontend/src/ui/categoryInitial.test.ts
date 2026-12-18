import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { CATEGORY_KEYS } from "../testing/categoryKeys";
import { categoryInitial } from "./categoryInitial";

describe("categoryInitial", () => {
  it.each(CATEGORY_KEYS)("%s devuelve la primera letra en mayúscula de su nombre en castellano", (key) => {
    const initial = categoryInitial(key);

    expect(initial).toHaveLength(1);
    expect(initial).toBe(initial.toLocaleUpperCase("es"));
    expect(initial).toBe(es.categories[key].charAt(0).toLocaleUpperCase("es"));
  });

  it("sale del nombre en castellano y no de la clave", () => {
    expect(categoryInitial("canoe")).toBe("P");
    expect(categoryInitial("ebike")).toBe("B");
  });

  it.each([["clave desconocida", "piragua-de-mar"], ["cadena vacía", ""], ["null", null]])(
    "%s no da letra",
    (_caso, slug) => {
      expect(categoryInitial(slug)).toBe("");
    },
  );

  it.each(["__proto__", "constructor", "toString", "hasOwnProperty"])("la clave heredada %s no da letra", (slug) => {
    expect(categoryInitial(slug)).toBe("");
  });
});
