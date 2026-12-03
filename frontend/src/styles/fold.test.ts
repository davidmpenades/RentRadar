import { describe, expect, it } from "vitest";

import panelSource from "../panel/ResultsPanel.tsx?raw";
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
  const FOCUSED_BUTTON = ".fold-button:focus-visible";
  const FOCUSED_CIRCLE = ".fold-button:focus-visible .fold-circle";

  it("la regla global de foco de index.css sigue siendo el anillo de 2 px en el azul, separado 2 px", () => {
    expect(ruleBody(indexCss, ":focus-visible")).toMatch(/outline:\s*2px solid var\(--color-accent\)/);
    expect(ruleBody(indexCss, ":focus-visible")).toMatch(/outline-offset:\s*2px/);
  });

  it("el botón no lleva anillo propio: sin outline ni desfase (el !important es por la regla global, que no va en capa)", () => {
    const body = ruleBody(css, FOCUSED_BUTTON);
    expect(body).toMatch(/outline:\s*none\s*!important/);
    expect(body).not.toMatch(/outline-offset/);
  });

  it("el anillo se dibuja en el círculo visible con el mismo grosor, estilo, color y desfase que el global", () => {
    const global = ruleBody(indexCss, ":focus-visible");
    const outline = /outline:\s*([^;]+);/.exec(global)?.[1];
    const offset = /outline-offset:\s*([^;]+);/.exec(global)?.[1];
    expect(outline).toBeDefined();
    expect(offset).toBeDefined();
    const body = ruleBody(css, FOCUSED_CIRCLE);
    expect(body).toContain(`outline: ${outline};`);
    expect(body).toContain(`outline-offset: ${offset};`);
  });

  it("solo el botón (para quitárselo) y el círculo tienen outline: no hay un segundo anillo", () => {
    const withOutline = rulesOf(css.replace(/\/\*[\s\S]*?\*\//g, ""))
      .filter((rule) => /(?<![\w-])outline(?:-[a-z]+)?\s*:/.test(rule.body))
      .map((rule) => rule.selector);
    expect(withOutline).toEqual([FOCUSED_BUTTON, FOCUSED_CIRCLE]);
  });

  it("el botón es redondo, como su círculo", () => {
    expect(ruleBody(css, ".fold-button")).toMatch(/border-radius:\s*(9999px|50%)/);
  });
});

describe("fold.css: contorno de dos tonos", () => {
  const number = (source: string, pattern: RegExp) => Number(pattern.exec(source)?.[1]);
  const visibleRadius = number(indexCss, /--fold-visible:\s*(\d+)px/) / 2;
  const ringWidth = number(ruleBody(indexCss, ":focus-visible"), /outline:\s*(\d+)px/);
  const ringOffset = number(ruleBody(css, ".fold-button:focus-visible .fold-circle"), /outline-offset:\s*(-?\d+)px/);
  const reach = number(ruleBody(css, '.fold-button[data-piece="bar"]'), /--fold-reach:\s*(\d+)px/);
  const halo = /box-shadow:\s*0 0 0 (\d+)px (?:#fff|#ffffff|white)\b/.exec(ruleBody(css, ".fold-circle"));
  const haloWidth = Number(halo?.[1] ?? 0);

  // El anillo es el outline del círculo visible: empieza a su radio más el desfase
  const ringStart = visibleRadius + ringOffset;

  it("el círculo lleva un halo blanco de 2 px, sin desenfoque ni desfase, como primera sombra", () => {
    expect(halo).not.toBeNull();
    expect(haloWidth).toBe(2);
  });

  it("el halo rodea el borde del círculo: de 14 a 16 px de radio", () => {
    expect([visibleRadius, visibleRadius + haloWidth]).toEqual([14, 16]);
  });

  it("con foco, el anillo empieza donde acaba el halo", () => {
    expect(ringStart).toBe(visibleRadius + haloWidth);
  });

  it("ni el halo ni el anillo pasan del radio 18 px", () => {
    expect(visibleRadius + haloWidth).toBeLessThanOrEqual(18);
    expect(ringStart + ringWidth).toBeLessThanOrEqual(18);
  });

  it("el alcance que usa la posición del círculo de la barra es el radio del círculo más el halo más el grosor del anillo", () => {
    expect(reach).toBe(visibleRadius + haloWidth + ringWidth);
  });

  it("el halo es siempre visible: ninguna otra regla cambia la sombra del círculo", () => {
    const shadowed = rulesOf(css.replace(/\/\*[\s\S]*?\*\//g, "")).filter((rule) => /\.fold-circle\b/.test(rule.selector) && /box-shadow\s*:/.test(rule.body));
    expect(shadowed.map((rule) => rule.selector)).toEqual([".fold-circle"]);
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
  // El círculo baja del borde superior de su zona lo que el halo y el anillo sobresalen del círculo
  const reach = Number(/--fold-reach:\s*(\d+)px/.exec(ruleBody(css, BAR))?.[1]);
  const DROP = reach - VISIBLE / 2;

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
    return {
      zone: { x: left, y: top, w: HIT, h: HIT },
      circle: { x: left + (HIT - VISIBLE) / 2, y: top + DROP, w: VISIBLE, h: VISIBLE },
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

  it("el círculo visible queda 4 px por debajo del borde superior de su zona: el alcance del halo y del anillo menos su radio", () => {
    const body = ruleBody(css, BAR);
    expect(DROP).toBe(4);
    expect(body).toMatch(/padding-top:\s*calc\(var\(--fold-reach\) - var\(--fold-visible\) \/ 2\)/);
    expect(body).toMatch(/align-content:\s*start/);
  });

  it("plegada, la zona va arriba de la zona del mapa, en el mismo x, y el círculo conserva los 4 px", () => {
    const body = ruleBody(css, BAR_FOLDED);
    expect(body).toMatch(/(?<![\w-])top:\s*0(?![\d.])/);
    expect(body).not.toMatch(/padding-top/);
    expect(body).not.toMatch(/(?<![\w-])left:/);
  });

  it.each([
    { layout: "narrow", circle: [160, 188], zone: [156, 200] },
    { layout: "wide", circle: [114, 142], zone: [110, 154] },
  ] as const)("barra desplegada, $layout: círculo en y $circle y zona en y $zone (medidas de referencia del plan)", ({ layout, circle, zone }) => {
    const found = rectangles(layout, false);
    expect([found.circle.y, found.circle.y + found.circle.h]).toEqual(circle);
    expect([found.zone.y, found.zone.y + found.zone.h]).toEqual(zone);
  });

  it.each(["narrow", "wide"] as const)("barra desplegada, %s: ni el círculo, con su halo y su anillo (radio 18 px), ni la zona suben por encima de los chips", (layout) => {
    const barBottom = TOP_BAR + FILTER_BAR[layout];
    const chipsBottom = barBottom - (layout === "narrow" ? narrow().gap : wide().gap);
    const found = rectangles(layout, false);
    expect(found.zone.y).toBeGreaterThanOrEqual(chipsBottom);
    expect(found.circle.y).toBeGreaterThanOrEqual(chipsBottom);
    expect(found.circle.y + VISIBLE / 2 - reach).toBeGreaterThanOrEqual(chipsBottom);
    // El círculo cruza el borde inferior de la barra
    expect(found.circle.y).toBeLessThan(barBottom);
    expect(found.circle.y + found.circle.h).toBeGreaterThan(barBottom);
  });

  it.each(["narrow", "wide"] as const)("barra plegada, %s: la zona desde el borde de arriba de la zona del mapa y el círculo 4 px por debajo, sin que el radio 18 px salga de ella", (layout) => {
    const found = rectangles(layout, true);
    expect(found.zone.y).toBe(TOP_BAR);
    expect(found.circle.y).toBe(TOP_BAR + 4);
    expect(found.circle.y + VISIBLE / 2 - reach).toBeGreaterThanOrEqual(TOP_BAR);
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
        // También el radio 18 px del halo y del anillo
        expect(circle.x + VISIBLE / 2 - reach).toBeGreaterThanOrEqual(zone.x);
        expect(circle.x + VISIBLE / 2 + reach).toBeLessThanOrEqual(zone.x + zone.w);
        expect(circle.y + VISIBLE / 2 + reach).toBeLessThanOrEqual(zone.y + zone.h);
      }
    }
  });
});

describe("fold.css: posición del círculo del panel", () => {
  const PANEL = '.fold-button[data-piece="panel"]';
  const PANEL_FOLDED = '.fold-button[data-piece="panel"][aria-expanded="false"]';
  const WIDE_HEADER = "@media (min-width: 900px)";
  const PLACEMENT = ["left", "right", "top", "bottom"];

  // Reglas fuera de los @media anchos y dentro de ellos (puede haber más de un bloque)
  const wideBlocks: string[] = [];
  let outsideWide = css;
  for (let body = blockBody(outsideWide, WIDE_HEADER); body !== ""; body = blockBody(outsideWide, WIDE_HEADER)) {
    wideBlocks.push(body);
    const start = outsideWide.indexOf(WIDE_HEADER);
    outsideWide = outsideWide.slice(0, start) + outsideWide.slice(outsideWide.indexOf("{", start) + 1 + body.length + 1);
  }
  const insideWide = wideBlocks.join("\n");

  const declarations = (body: string) =>
    Object.fromEntries([...body.matchAll(/(?<![\w-])([a-z][a-z-]*)\s*:\s*([^;]+);/g)].map((found) => [found[1], (found[2] ?? "").trim()]));
  const placement = (rule: string, where: string) =>
    Object.fromEntries(Object.entries(declarations(ruleBody(where, rule))).filter(([name]) => PLACEMENT.includes(name)));

  // Si cambian estas medidas de ResultsPanel hay que recalcular la posición del círculo
  describe("las medidas del panel de las que sale la posición", () => {
    it("la columna mide 400 px desde 900 px y el panel mide la variable de altura por debajo", () => {
      expect(panelSource).toContain("min-[900px]:w-[400px]");
      expect(panelSource).toContain("h-(--panel-height)");
      expect(panelSource).toContain("bottom-0");
      expect(panelSource).toContain("min-[900px]:inset-y-0");
    });

    it("la variable de altura es max(40dvh, 15rem)", () => {
      expect(indexCss).toMatch(/--panel-height:\s*max\(40dvh,\s*15rem\);/);
    });

    it("el aside del panel tiene z-index 10 y el círculo queda por encima, por debajo del aviso", () => {
      expect(panelSource).toContain("z-10");
      const circle = Number(/z-index:\s*(\d+)/.exec(ruleBody(outsideWide, PANEL))?.[1]);
      expect(circle).toBeGreaterThanOrEqual(11);
      expect(circle).toBeLessThanOrEqual(19);
    });
  });

  it("se coloca en absoluto y solo con left, right, top y bottom: ni transform, ni translate, ni margin", () => {
    expect(ruleBody(outsideWide, PANEL)).toMatch(/position:\s*absolute/);
    for (const [rule, where] of [[PANEL, outsideWide], [PANEL_FOLDED, outsideWide], [PANEL, insideWide], [PANEL_FOLDED, insideWide]] as const) {
      const body = ruleBody(where, rule);
      expect(body, `falta la regla ${rule}`).not.toBe("");
      for (const name of Object.keys(declarations(body))) {
        expect(["position", "z-index", ...PLACEMENT], `${rule}: ${name}`).toContain(name);
      }
    }
  });

  // Zona de 44 px centrada en x y sobre el borde superior del panel: la mitad de la zona por encima de la altura del panel
  it("por debajo de 900 px, desplegado: centrado en x y sobre el borde superior del panel", () => {
    expect(placement(PANEL, outsideWide)).toEqual({
      left: "calc(50% - var(--fold-hit) / 2)",
      bottom: "calc(var(--panel-height) - var(--fold-hit) / 2)",
    });
  });

  it("por debajo de 900 px, plegado: la zona pegada al borde inferior de la zona del mapa, sin cambiar de x", () => {
    expect(placement(PANEL_FOLDED, outsideWide)).toEqual({ bottom: "0" });
  });

  // El centro de la zona de 44 px en el borde derecho de la columna de 400 px y en la mitad de la altura de la zona del mapa
  it("desde 900 px, desplegado: sobre el borde derecho de la columna y centrado en vertical", () => {
    expect(placement(PANEL, insideWide)).toEqual({
      top: "calc(50% - var(--fold-hit) / 2)",
      left: "calc(400px - var(--fold-hit) / 2)",
      bottom: "auto",
    });
  });

  // El bottom: auto es porque la regla plegada de por debajo de 900 px (más específica) fija bottom: 0
  it("desde 900 px, plegado: la zona pegada al borde izquierdo de la zona del mapa y sin bottom", () => {
    expect(placement(PANEL_FOLDED, insideWide)).toEqual({ left: "0", bottom: "auto" });
  });
});
