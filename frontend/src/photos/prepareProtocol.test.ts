import { describe, expect, it } from "vitest";

import { parsePrepareRequest, parsePrepareResponse } from "./prepareProtocol";

const frame = { x: 0, y: 0, width: 800, height: 600 };

function bitmap(width: number, height: number) {
  return { width, height, close: () => undefined };
}

describe("parsePrepareRequest", () => {
  it("acepta abrir un fichero", () => {
    const file = new Blob(["x"]);
    expect(parsePrepareRequest({ type: "open", file })).toEqual({ type: "open", file });
  });

  it("acepta preparar con un marco y un giro", () => {
    expect(parsePrepareRequest({ type: "render", frame, turns: 3 })).toEqual({ type: "render", frame, turns: 3 });
  });

  it.each([
    ["nada", undefined],
    ["una cadena", "open"],
    ["un tipo desconocido", { type: "close" }],
    ["abrir sin fichero", { type: "open" }],
    ["abrir con algo que no es un blob", { type: "open", file: "foto.jpg" }],
    ["preparar sin giro", { type: "render", frame }],
    ["preparar con un giro de 4", { type: "render", frame, turns: 4 }],
    ["preparar con un giro fraccionario", { type: "render", frame, turns: 0.5 }],
    ["preparar sin marco", { type: "render", turns: 0 }],
    ["preparar con un marco no entero", { type: "render", frame: { ...frame, x: 0.5 }, turns: 0 }],
    ["preparar con un marco sin alto", { type: "render", frame: { x: 0, y: 0, width: 8 }, turns: 0 }],
    ["preparar con un valor no finito", { type: "render", frame: { ...frame, width: Infinity }, turns: 0 }],
  ])("rechaza %s", (_name, data) => {
    expect(parsePrepareRequest(data)).toBeNull();
  });
});

describe("parsePrepareResponse", () => {
  it("acepta la foto abierta con su imagen de trabajo", () => {
    const working = bitmap(1707, 2560);
    expect(parsePrepareResponse({ type: "opened", size: { width: 5152, height: 7728 }, working })).toEqual({
      type: "opened",
      size: { width: 5152, height: 7728 },
      working,
    });
  });

  it("acepta el JPEG preparado", () => {
    const blob = new Blob(["x"], { type: "image/jpeg" });
    expect(parsePrepareResponse({ type: "rendered", blob, width: 1600, height: 1200 })).toEqual({
      type: "rendered",
      blob,
      width: 1600,
      height: 1200,
    });
  });

  it.each(["unreadable", "cannotPrepare"])("acepta el fallo «%s»", (reason) => {
    expect(parsePrepareResponse({ type: "failed", reason })).toEqual({ type: "failed", reason });
  });

  const working = bitmap(100, 100);
  it.each([
    ["nada", null],
    ["un tipo desconocido", { type: "done" }],
    ["un fallo con otro motivo", { type: "failed", reason: "timeout" }],
    ["un fallo sin motivo", { type: "failed" }],
    ["una foto abierta sin imagen de trabajo", { type: "opened", size: { width: 10, height: 10 } }],
    ["una imagen de trabajo sin close", { type: "opened", size: { width: 10, height: 10 }, working: { width: 10, height: 10 } }],
    ["una imagen de trabajo vacía", { type: "opened", size: { width: 10, height: 10 }, working: bitmap(0, 10) }],
    ["una imagen de trabajo mayor de 2560", { type: "opened", size: { width: 4000, height: 10 }, working: bitmap(2561, 10) }],
    ["un tamaño con decimales", { type: "opened", size: { width: 10.5, height: 10 }, working }],
    ["un tamaño de cero", { type: "opened", size: { width: 0, height: 10 }, working }],
    ["un tamaño absurdo", { type: "opened", size: { width: 1e9, height: 10 }, working }],
    ["un JPEG que no es un blob", { type: "rendered", blob: "x", width: 800, height: 600 }],
    ["un blob que no es JPEG", { type: "rendered", blob: new Blob(["x"], { type: "image/png" }), width: 800, height: 600 }],
    ["un JPEG de más de 1600", { type: "rendered", blob: new Blob(["x"], { type: "image/jpeg" }), width: 1604, height: 1203 }],
    ["un JPEG que no es 4:3", { type: "rendered", blob: new Blob(["x"], { type: "image/jpeg" }), width: 800, height: 601 }],
    ["un JPEG de menos de 400 × 300", { type: "rendered", blob: new Blob(["x"], { type: "image/jpeg" }), width: 396, height: 297 }],
  ])("rechaza %s", (_name, data) => {
    expect(parsePrepareResponse(data)).toBeNull();
  });
});
