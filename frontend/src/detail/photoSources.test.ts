import { describe, expect, it } from "vitest";

import rulesSource from "../../../backend/apps/photos/rules.py?raw";
import { photoSources, THUMB_WIDTH } from "./photoSources";

const ASSET = "87508ffc-8a25-4c3f-8bb2-fecb7bab8957";
const PHOTO = "4cd546e8-bde9-47e5-afc7-1d11b148c75b";
const BASE = `/api/v1/public/assets/${ASSET}/photos/${PHOTO}`;

describe("photoSources", () => {
  it("src es la versión grande y srcSet ofrece la miniatura de 400 y la grande con su ancho", () => {
    expect(photoSources(ASSET, { public_id: PHOTO, width: 1600 })).toEqual({
      src: `${BASE}/large/`,
      srcSet: `${BASE}/thumb/ 400w, ${BASE}/large/ 1600w`,
    });
  });

  it("una vertical anota su ancho real", () => {
    expect(photoSources(ASSET, { public_id: PHOTO, width: 900 }).srcSet).toBe(
      `${BASE}/thumb/ 400w, ${BASE}/large/ 900w`,
    );
  });

  it.each([400, 399, 100])("con ancho %f no repite descriptor: solo la grande", (width) => {
    expect(photoSources(ASSET, { public_id: PHOTO, width })).toEqual({
      src: `${BASE}/large/`,
      srcSet: undefined,
    });
  });
});

// Rojo si: el backend cambia el ancho de la miniatura y el srcset sigue anunciando el anterior
describe("THUMB_WIDTH", () => {
  it("es el ancho de THUMB_SIZE en el backend", () => {
    const backendWidth = Number(/^THUMB_SIZE = \((\d+), \d+\)/m.exec(rulesSource)?.[1]);
    expect(backendWidth).toBeGreaterThan(0);
    expect(THUMB_WIDTH).toBe(backendWidth);
  });
});
