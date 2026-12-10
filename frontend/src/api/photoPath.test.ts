import { describe, expect, it } from "vitest";

import { photoPath } from "./photoPath";

describe("photoPath", () => {
  it("apunta a la foto pública del bien en el tamaño pedido", () => {
    expect(photoPath("a-1", "p-2", "thumb")).toBe("/api/v1/public/assets/a-1/photos/p-2/thumb/");
    expect(photoPath("a-1", "p-2", "large")).toBe("/api/v1/public/assets/a-1/photos/p-2/large/");
  });

  it("no deja que un identificador cambie la ruta", () => {
    expect(photoPath("../x", "p?q#", "thumb")).toBe("/api/v1/public/assets/..%2Fx/photos/p%3Fq%23/thumb/");
  });
});
