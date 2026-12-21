import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { PinPauseButton } from "./CoverPin";

const render = (paused: boolean) => renderToStaticMarkup(createElement(PinPauseButton, { paused, onToggle: () => undefined }));

describe("PinPauseButton", () => {
  it("se llama «Pausar la animación» mientras el pin se mueve y «Reanudar la animación» cuando está pausado", () => {
    expect(render(false)).toContain('aria-label="Pausar la animación"');
    expect(render(true)).toContain('aria-label="Reanudar la animación"');
  });

  it("no declara estado de pulsado: el cambio de nombre ya dice qué hará", () => {
    expect(render(false)).not.toContain("aria-pressed");
    expect(render(true)).not.toContain("aria-pressed");
  });
});
