import { describe, expect, it } from "vitest";

import { destinationPoint } from "./geodesy";
import { assetsAtPoint } from "./hitTest";

const CENTER = { latitude: 39.47, longitude: -0.38 };

function asset(id: string, radius: number, center = CENTER) {
  return { public_id: id, privacy_radius: radius, ...center };
}

describe("assetsAtPoint", () => {
  it("devuelve el bien cuyo círculo contiene el punto", () => {
    expect(assetsAtPoint(CENTER, [asset("a", 500)])).toEqual(["a"]);
  });

  it("no devuelve nada fuera de todo círculo", () => {
    const outside = destinationPoint(CENTER, 0, 600);
    expect(assetsAtPoint(outside, [asset("a", 500)])).toEqual([]);
  });

  it("incluye el borde exacto del círculo", () => {
    const radius = 500;
    const onEdge = destinationPoint(CENTER, Math.PI / 3, radius);
    expect(assetsAtPoint(onEdge, [asset("a", radius)])).toEqual(["a"]);
    expect(assetsAtPoint(destinationPoint(CENTER, Math.PI / 3, radius + 1), [asset("a", radius)])).toEqual([]);
  });

  it("devuelve los dos bienes que comparten círculo", () => {
    expect(assetsAtPoint(CENTER, [asset("a", 500), asset("b", 500)])).toEqual(["a", "b"]);
  });

  it("devuelve los bienes de círculos distintos que se solapan en el punto, en el orden de la respuesta", () => {
    const other = destinationPoint(CENTER, Math.PI / 2, 400);
    const between = destinationPoint(CENTER, Math.PI / 2, 200);
    const assets = [asset("a", 500), asset("far", 100, destinationPoint(CENTER, 0, 5000)), asset("b", 500, other)];
    expect(assetsAtPoint(between, assets)).toEqual(["a", "b"]);
  });

  it("deja fuera el círculo pequeño que solo toca la zona de otro mayor", () => {
    const edge = destinationPoint(CENTER, Math.PI / 2, 450);
    const small = asset("small", 50, destinationPoint(CENTER, Math.PI / 2, 600));
    expect(assetsAtPoint(edge, [asset("big", 500), small])).toEqual(["big"]);
  });

  it("no devuelve nada con una lista vacía", () => {
    expect(assetsAtPoint(CENTER, [])).toEqual([]);
  });
});
