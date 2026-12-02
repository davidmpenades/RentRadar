import { describe, expect, it } from "vitest";

import filterBarSource from "../search/FilterBar.tsx?raw";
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

describe("fold.css: posición del círculo de la barra", () => {
  const BAR = '.fold-button[data-piece="bar"]';
  const BAR_FOLDED = '.fold-button[data-piece="bar"][aria-expanded="false"]';
  const WIDE = "@media (min-width: 900px)";
  // Medidas de la 008: barra superior y barra de filtros por debajo de 900 px y desde 900 px
  const TOP_BAR = 56;
  const FILTER_BAR = { narrow: 108, wide: 64 };
  const VISIBLE = 28;
  const HIT = 44;

  const variable = (body: string, name: string) => Number(new RegExp(`${name}:\\s*(\\d+)px`).exec(body)?.[1]);
  const narrow = () => ({
    gap: variable(ruleBody(css, BAR), "--fold-bar-gap"),
    left: variable(ruleBody(css, BAR), "--fold-bar-left"),
  });
  const wide = () => {
    const body = ruleBody(blockBody(css, WIDE), BAR);
    return { gap: variable(body, "--fold-bar-gap"), left: variable(body, "--fold-bar-left") };
  };

  // Rectángulos relativos a la ventana, con las expresiones que fija el CSS y las medidas de arriba
  function rectangles(layout: "narrow" | "wide", barFolded: boolean) {
    const { gap, left } = layout === "narrow" ? narrow() : wide();
    const zoneOfMap = barFolded ? TOP_BAR : TOP_BAR + FILTER_BAR[layout];
    const top = barFolded ? zoneOfMap : zoneOfMap - gap;
    const circleOffset = barFolded ? 0 : Math.max(0, gap - VISIBLE / 2);
    return {
      zone: { x: left, y: top, w: HIT, h: HIT },
      circle: { x: left + (HIT - VISIBLE) / 2, y: top + circleOffset, w: VISIBLE, h: VISIBLE },
    };
  }

  // Si cambian estas clases de FilterBar hay que recalcular --fold-bar-gap (8 y 10 px) y --fold-bar-left (400 px) en fold.css
  describe("las medidas de FilterBar de las que salen las variables", () => {
    const classesAround = (pattern: RegExp) => (pattern.exec(filterBarSource)?.[1] ?? "").split(/\s+/).filter(Boolean);
    const bar = () => classesAround(/<div className="([^"]*)">\s*<form\b[^>]*role="search"/);
    const form = () => classesAround(/<form\b[^>]*role="search"[^>]*className="([^"]*)"/);
    const chips = () => classesAround(/role="group"[^>]*className="([^"]*)"/);

    it("el alto de la barra es de 108 px por debajo de 900 px y de 64 px desde 900 px", () => {
      expect(bar()).toContain("h-27");
      expect(bar()).toContain("min-[900px]:h-16");
      // En Tailwind, h-N mide N × 4 px
      expect(27 * 4).toBe(FILTER_BAR.narrow);
      expect(16 * 4).toBe(FILTER_BAR.wide);
    });

    it("por debajo de 900 px, la barra en columna con 4 px de relleno abajo y el grupo de chips con 4 px: 8 px bajo los chips", () => {
      expect(bar()).toEqual(expect.arrayContaining(["flex-col", "py-1"]));
      expect(chips()).toEqual(expect.arrayContaining(["flex-1", "py-1"]));
    });

    it("desde 900 px, la barra en fila centra el grupo de chips sin relleno y su barra de desplazamiento es fina: 10 px bajo los chips si no ocupa sitio y 15 si lo ocupa", () => {
      expect(bar()).toEqual(
        expect.arrayContaining(["min-[900px]:flex-row", "min-[900px]:items-center", "min-[900px]:py-0"]),
      );
      expect(chips()).toContain("min-[900px]:[scrollbar-width:thin]");
      expect(chips()).toContain("[scrollbar-width:none]");
    });

    it("el formulario mide 400 px desde 900 px: de ahí sale la x del círculo", () => {
      expect(form()).toContain("min-[900px]:w-[400px]");
      expect(wide().left).toBe(400);
    });
  });

  it("se coloca en absoluto dentro de la zona del mapa y por debajo del aviso", () => {
    const body = ruleBody(css, BAR);
    expect(body).toMatch(/position:\s*absolute/);
    expect(body).toMatch(/left:\s*var\(--fold-bar-left\)/);
    const zIndex = Number(/z-index:\s*(\d+)/.exec(body)?.[1]);
    expect(zIndex).toBeGreaterThanOrEqual(1);
    expect(zIndex).toBeLessThan(20);
  });

  it("por debajo de 900 px: zona desde x = 0 y 8 px entre el borde de los chips y el de la barra", () => {
    expect(narrow()).toEqual({ gap: 8, left: 0 });
  });

  it("desde 900 px: zona desde x = 400 y 10 px entre el borde de los chips y el de la barra", () => {
    expect(wide()).toEqual({ gap: 10, left: 400 });
  });

  it("desplegada, la zona empieza en el borde inferior de los chips: sube tanto como el hueco", () => {
    expect(ruleBody(css, BAR)).toMatch(/top:\s*calc\(-1 \* var\(--fold-bar-gap\)\)/);
  });

  it("el círculo visible no sube por encima de la zona y queda centrado en el borde de la barra si cabe", () => {
    const body = ruleBody(css, BAR);
    expect(body).toMatch(/padding-top:\s*max\(0px,\s*calc\(var\(--fold-bar-gap\) - var\(--fold-visible\) \/ 2\)\)/);
    expect(body).toMatch(/align-content:\s*start/);
  });

  it("plegada, la zona va arriba de la zona del mapa, en el mismo x, con el círculo en su borde superior", () => {
    const body = ruleBody(css, BAR_FOLDED);
    expect(body).toMatch(/(?<![\w-])top:\s*0(?![\d.])/);
    expect(body).toMatch(/padding-top:\s*0(?![\d.])/);
    expect(body).not.toMatch(/(?<![\w-])left:/);
  });

  it.each([
    { layout: "narrow", circle: [156, 184], zone: [156, 200] },
    { layout: "wide", circle: [110, 138], zone: [110, 154] },
  ] as const)("barra desplegada, $layout: círculo en y $circle y zona en y $zone (medidas de referencia del plan)", ({ layout, circle, zone }) => {
    const found = rectangles(layout, false);
    expect([found.circle.y, found.circle.y + found.circle.h]).toEqual(circle);
    expect([found.zone.y, found.zone.y + found.zone.h]).toEqual(zone);
  });

  it.each(["narrow", "wide"] as const)("barra desplegada, %s: ni el círculo ni la zona suben por encima de los chips", (layout) => {
    const barBottom = TOP_BAR + FILTER_BAR[layout];
    const chipsBottom = barBottom - (layout === "narrow" ? narrow().gap : wide().gap);
    const found = rectangles(layout, false);
    expect(found.zone.y).toBeGreaterThanOrEqual(chipsBottom);
    expect(found.circle.y).toBeGreaterThanOrEqual(chipsBottom);
    // El círculo cruza el borde inferior de la barra
    expect(found.circle.y).toBeLessThan(barBottom);
    expect(found.circle.y + found.circle.h).toBeGreaterThan(barBottom);
  });

  it.each(["narrow", "wide"] as const)("barra plegada, %s: zona y círculo desde el borde de arriba de la zona del mapa", (layout) => {
    const found = rectangles(layout, true);
    expect(found.zone.y).toBe(TOP_BAR);
    expect(found.circle.y).toBe(TOP_BAR);
    expect(found.zone.x).toBe(layout === "narrow" ? 0 : 400);
  });

  it("desde 900 px, la zona no corta los chips ni con la barra de desplazamiento que no ocupa sitio (chips hasta y = 110) ni con la fina que sí (hasta y = 105)", () => {
    const chipsBottom = { overlay: 110, classic: 105 };
    const found = rectangles("wide", false);
    expect(found.zone.y).toBeGreaterThanOrEqual(chipsBottom.overlay);
    expect(found.zone.y).toBeGreaterThanOrEqual(chipsBottom.classic);
  });

  it("el círculo visible queda dentro de su zona pulsable en los dos estados y los dos anchos", () => {
    for (const layout of ["narrow", "wide"] as const) {
      for (const barFolded of [false, true]) {
        const { zone, circle } = rectangles(layout, barFolded);
        expect(circle.x).toBeGreaterThanOrEqual(zone.x);
        expect(circle.y).toBeGreaterThanOrEqual(zone.y);
        expect(circle.x + circle.w).toBeLessThanOrEqual(zone.x + zone.w);
        expect(circle.y + circle.h).toBeLessThanOrEqual(zone.y + zone.h);
      }
    }
  });
});
