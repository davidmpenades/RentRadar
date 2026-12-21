import { describe, expect, it } from "vitest";

import { hideOnError, showOnLoad } from "./imageVisibility";

const image = () => ({ style: { visibility: "visible" } }) as unknown as HTMLImageElement;

describe("imageVisibility", () => {
  it("oculta la imagen al fallar y la vuelve a mostrar al cargar", () => {
    const element = image();

    hideOnError({ currentTarget: element });
    expect(element.style.visibility).toBe("hidden");

    showOnLoad({ currentTarget: element });
    expect(element.style.visibility).toBe("visible");
  });
});
