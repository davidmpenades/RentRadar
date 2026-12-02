import { describe, expect, it } from "vitest";

import css from "./fold.css?raw";
import indexCss from "./index.css?raw";

// Cuerpo de la primera regla cuyo selector es exactamente `selector`
const ruleBody = (source: string, selector: string) => {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?:^|[}\\n,])\\s*${escaped}\\s*(?:,[^{]*)?\\{([^}]*)\\}`).exec(source)?.[1] ?? "";
};

// Contenido de un bloque @media o @layer, cerrado contando llaves
const blockBody = (source: string, header: string) => {
  const open = source.indexOf("{", source.indexOf(header));
  if (source.indexOf(header) === -1 || open === -1) return "";
  let depth = 0;
  for (let i = open; i < source.length; i++) {
    if (source[i] === "{") depth++;
    if (source[i] === "}" && --depth === 0) return source.slice(open + 1, i);
  }
  return "";
};

// Reglas planas con su selector y su cuerpo
function rulesOf(source: string) {
  return [...source.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((found) => ({
    selector: (found[1] ?? "").replace(/\s+/g, " ").trim(),
    body: found[2] ?? "",
  }));
}
const REDUCED_HEADER = "@media (prefers-reduced-motion: reduce)";

// El CSS sin el bloque de movimiento reducido
function withoutReducedMotion(source: string) {
  const start = source.indexOf(REDUCED_HEADER);
  if (start === -1) return source;
  const body = blockBody(source, REDUCED_HEADER);
  const end = source.indexOf("{", start) + 1 + body.length + 1;
  return source.slice(0, start) + source.slice(end);
}

const DIRECTIONS = ["up", "down", "left", "right"] as const;

describe("fold.css: tamaños", () => {
  it("index.css importa fold.css", () => {
    expect(indexCss).toMatch(/@import\s+"\.\/fold\.css";/);
  });

  it("index.css fija la zona pulsable en 44 px y el círculo visible en 28 px", () => {
    expect(indexCss).toMatch(/--fold-hit:\s*44px;/);
    expect(indexCss).toMatch(/--fold-visible:\s*28px;/);
  });

  it("el botón mide la zona pulsable en las dos dimensiones", () => {
    const body = ruleBody(css, ".fold-button");
    expect(body).toMatch(/\bwidth:\s*var\(--fold-hit\)/);
    expect(body).toMatch(/\bheight:\s*var\(--fold-hit\)/);
  });

  it("el círculo visible mide la medida visible y es redondo", () => {
    const body = ruleBody(css, ".fold-circle");
    expect(body).toMatch(/\bwidth:\s*var\(--fold-visible\)/);
    expect(body).toMatch(/\bheight:\s*var\(--fold-visible\)/);
    expect(body).toMatch(/border-radius:\s*(9999px|50%)/);
  });

  it("el punto tiene forma y tamaño propios, no solo color", () => {
    const body = ruleBody(css, ".fold-dot");
    expect(body).toMatch(/\bwidth:\s*\d+px/);
    expect(body).toMatch(/\bheight:\s*\d+px/);
    expect(body).toMatch(/border-radius:\s*(9999px|50%)/);
    expect(body).toMatch(/\bborder:\s*\d+px solid|box-shadow:/);
  });
});

describe("fold.css: giro del chevron", () => {
  it.each(DIRECTIONS)("hay una regla de giro para el sentido %s", (direction) => {
    const body = ruleBody(css, `.fold-button[data-direction="${direction}"] .fold-chevron`);
    expect(body).toMatch(/transform:\s*rotate\(-?\d+deg\)/);
  });

  it("los cuatro sentidos giran ángulos distintos", () => {
    const angles = DIRECTIONS.map((direction) => {
      const body = ruleBody(css, `.fold-button[data-direction="${direction}"] .fold-chevron`);
      return /rotate\((-?\d+)deg\)/.exec(body)?.[1];
    });
    expect(angles.every((angle) => angle !== undefined)).toBe(true);
    expect(new Set(angles).size).toBe(4);
  });

  it("el giro dura como máximo 200 ms", () => {
    const body = ruleBody(css, ".fold-chevron");
    const duration = /transition:[^;]*\btransform\s+(\d+)ms/.exec(body)?.[1];
    expect(duration).toBeDefined();
    expect(Number(duration)).toBeGreaterThan(0);
    expect(Number(duration)).toBeLessThanOrEqual(200);
  });

  it("con movimiento reducido no hay giro animado", () => {
    const reduced = blockBody(css, "@media (prefers-reduced-motion: reduce)");
    expect(reduced).not.toBe("");
    expect(ruleBody(reduced, ".fold-chevron")).toMatch(/transition:\s*none/);
  });

  it("toda regla con transición tiene, con movimiento reducido, otra con el mismo selector y transition: none", () => {
    const animated = rulesOf(withoutReducedMotion(css)).filter((rule) => /\btransition\s*:\s*(?!none)/.test(rule.body));
    expect(animated.length).toBeGreaterThan(0);
    const reduced = rulesOf(blockBody(css, REDUCED_HEADER));
    for (const rule of animated) {
      const pair = reduced.find((candidate) => candidate.selector === rule.selector);
      expect(pair, `sin pareja con movimiento reducido: ${rule.selector}`).toBeDefined();
      expect(pair?.body).toMatch(/\btransition\s*:\s*none\b/);
    }
  });
});

describe("fold.css: foco", () => {
  it("la regla global de foco de index.css sigue siendo el anillo de 2 px en el azul, separado 2 px", () => {
    expect(ruleBody(indexCss, ":focus-visible")).toMatch(/outline:\s*2px solid var\(--color-accent\)/);
    expect(ruleBody(indexCss, ":focus-visible")).toMatch(/outline-offset:\s*2px/);
  });

  it("reutiliza ese anillo: fold.css no declara outline propio, solo acerca el desfase", () => {
    const properties = [...css.matchAll(/(?<![\w-])(outline(?:-[a-z]+)?)\s*:/g)].map((found) => found[1]);
    expect(properties).toEqual(["outline-offset"]);
  });

  it("el desfase mete el anillo en la zona pulsable hasta quedar a 2 px del círculo visible", () => {
    // (44 - 28) / 2 - 2 = 6; el !important es por la regla global, que no va en capa
    const body = ruleBody(css, ".fold-button:focus-visible");
    expect(body).toMatch(/outline-offset:\s*-6px\s*!important/);
  });

  it("el botón es redondo para que el anillo rodee un círculo y no un cuadrado", () => {
    expect(ruleBody(css, ".fold-button")).toMatch(/border-radius:\s*(9999px|50%)/);
  });
});
