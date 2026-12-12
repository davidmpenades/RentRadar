import { describe, expect, it } from "vitest";

import { loginPathFor, validReturnPath } from "./returnAfterLogin";

const ID = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";

describe("validReturnPath", () => {
  it.each([
    "/",
    "/map",
    "/messages",
    `/messages/${ID}`,
    `/map/assets/${ID}`,
    "/map?x=1",
    "/messages#x",
    "/a/b/c",
  ])("acepta la ruta relativa %j", (path) => {
    expect(validReturnPath(path)).toBe(path);
  });

  it.each([
    ["dos barras (mismo esquema, otro host)", "//evil.example"],
    ["dos barras con ruta", "//evil.example/map"],
    ["esquema https", "https://evil.example"],
    ["esquema http", "http://evil.example/map"],
    ["barra invertida tras la barra", "/\\evil.example"],
    ["barra invertida al inicio", "\\\\evil.example"],
    ["barra invertida en medio", "/map\\x"],
    ["esquema javascript", "javascript:alert(1)"],
    ["esquema data", "data:text/html,x"],
    ["sin barra inicial", "map"],
    ["vacío", ""],
    ["espacio antes de la barra", " /map"],
    ["tabulador que el navegador elimina", "/\t/evil.example"],
    ["salto de línea que el navegador elimina", "/\n/evil.example"],
    ["retorno de carro", "/map\r"],
    ["nulo", "/map\u0000"],
    ["supresión", "/map\u007f"],
    ["control C1", "/map\u0085"],
  ])("rechaza %s: %j", (_label, raw) => {
    expect(validReturnPath(raw)).toBeNull();
  });

  it.each([null, undefined, 3, {}, ["/map"]])("rechaza lo que no es una cadena: %j", (raw) => {
    expect(validReturnPath(raw)).toBeNull();
  });
});

describe("loginPathFor", () => {
  it("lleva el destino codificado en next", () => {
    expect(loginPathFor(`/map/assets/${ID}`)).toBe(`/login?next=${encodeURIComponent(`/map/assets/${ID}`)}`);
  });

  it("codifica la consulta y el fragmento del destino para que no se mezclen con los de la entrada", () => {
    const query = new URLSearchParams(loginPathFor("/map?x=1&y=2#z").split("?")[1]);
    expect(query.get("next")).toBe("/map?x=1&y=2#z");
  });

  it.each(["//evil.example", "https://evil.example", "/\\evil.example", "javascript:alert(1)", "/\t/evil.example", ""])(
    "con un destino no válido (%j) deja la entrada a secas",
    (path) => {
      expect(loginPathFor(path)).toBe("/login");
    },
  );
});
