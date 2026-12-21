import { describe, expect, it } from "vitest";

import openapi from "../../../backend/openapi.json";
import { ownPhotoPath } from "./ownPhotoPath";

const ASSET = "5b1c5d50-2f9f-4a0a-8a43-0e2f3d7c9c11";
const PHOTO = "0e2f3d7c-9c11-4a0a-8a43-5b1c5d502f9f";

describe("ownPhotoPath", () => {
  it("apunta a la foto privada del bien en el tamaño pedido", () => {
    expect(ownPhotoPath(ASSET, PHOTO, "thumb")).toBe(`/api/v1/me/assets/${ASSET}/photos/${PHOTO}/thumb/`);
    expect(ownPhotoPath(ASSET, PHOTO, "large")).toBe(`/api/v1/me/assets/${ASSET}/photos/${PHOTO}/large/`);
  });

  it("es una ruta del contrato", () => {
    expect(Object.keys(openapi.paths)).toContain("/api/v1/me/assets/{asset_id}/photos/{photo_id}/{size}/");
    expect(openapi.paths["/api/v1/me/assets/{asset_id}/photos/{photo_id}/{size}/"].get.operationId).toBe("getOwnAssetPhoto");
  });

  it.each([
    ["../x", PHOTO],
    [ASSET, "p?q#"],
    ["", PHOTO],
    [ASSET.toUpperCase(), PHOTO],
    [ASSET, `${PHOTO}/large`],
    ["mine", "photo"],
  ])("rechaza un identificador que no es un UUID (%s, %s)", (asset, photo) => {
    expect(() => ownPhotoPath(asset, photo, "thumb")).toThrow(RangeError);
  });
});
