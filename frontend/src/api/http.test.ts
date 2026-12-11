import { describe, expect, it, vi } from "vitest";
import { hasJsonContentType, readJsonOrUndefined } from "./http";

function responseWith(contentType: string | null): Response {
  const headers = contentType === null ? undefined : { "Content-Type": contentType };
  return new Response(null, { headers });
}

describe("hasJsonContentType", () => {
  it.each([
    "application/json",
    "application/json; charset=utf-8",
    "Application/JSON",
    " application/json ",
    "application/json ;charset=utf-8",
  ])("acepta %j", (contentType) => {
    expect(hasJsonContentType(responseWith(contentType))).toBe(true);
  });

  it.each([
    "text/html",
    "application/jsonx",
    "application/json-patch+json",
    "application/problem+json",
    "",
  ])("rechaza %j", (contentType) => {
    expect(hasJsonContentType(responseWith(contentType))).toBe(false);
  });

  it("rechaza una respuesta sin cabecera", () => {
    expect(hasJsonContentType(responseWith(null))).toBe(false);
  });
});

describe("readJsonOrUndefined", () => {
  function json(body: string, contentType: string | null = "application/json"): Response {
    const headers = contentType === null ? undefined : { "Content-Type": contentType };
    return new Response(body, { headers });
  }

  it("devuelve el JSON de una respuesta JSON", async () => {
    expect(await readJsonOrUndefined(json('{"a":1}'))).toEqual({ a: 1 });
  });

  it("devuelve undefined si la respuesta no declara JSON, sin leer el cuerpo", async () => {
    const response = json("<html></html>", "text/html");
    expect(await readJsonOrUndefined(response)).toBeUndefined();
    expect(response.bodyUsed).toBe(false);
  });

  it("devuelve undefined si no hay cabecera de tipo", async () => {
    expect(await readJsonOrUndefined(json("{}", null))).toBeUndefined();
  });

  it("devuelve undefined si el JSON está roto", async () => {
    expect(await readJsonOrUndefined(json('{"a":'))).toBeUndefined();
  });

  it("devuelve undefined con el cuerpo vacío", async () => {
    expect(await readJsonOrUndefined(json(""))).toBeUndefined();
  });

  it("propaga un error que no es de sintaxis", async () => {
    const failure = new TypeError("cuerpo cortado");
    const response = json("{}");
    vi.spyOn(response, "json").mockRejectedValue(failure);
    await expect(readJsonOrUndefined(response)).rejects.toBe(failure);
  });
});
