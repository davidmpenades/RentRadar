import { describe, expect, it } from "vitest";

import indexCss from "../styles/index.css?raw";
import topBarSource from "./TopBar.tsx?raw";

const REM_PER_TAILWIND_STEP = 0.25;

// Altura de la barra en rem según su clase h-N de Tailwind (una unidad son 0,25 rem)
const barHeightRem = (source: string) => {
  const header = /<header\b[^>]*className="([^"]*)"/.exec(source)?.[1] ?? "";
  const step = /(?:^|\s)h-(\d+)(?:\s|$)/.exec(header)?.[1];
  return step === undefined ? null : Number(step) * REM_PER_TAILWIND_STEP;
};

const tokenRem = (css: string) => {
  const value = /--top-bar-height:\s*([\d.]+)rem\s*;/.exec(css)?.[1];
  return value === undefined ? null : Number(value);
};

describe("--top-bar-height", () => {
  it("coincide con la altura h-N de la barra", () => {
    expect(barHeightRem(topBarSource)).not.toBeNull();
    expect(tokenRem(indexCss)).not.toBeNull();
    expect(tokenRem(indexCss)).toBe(barHeightRem(topBarSource));
  });
});
