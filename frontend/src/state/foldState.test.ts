import { describe, expect, it } from "vitest";

import indexCss from "../styles/index.css?raw";
import {
  CONTROLS_EXTENT_PX,
  coversMapControls,
  foldReducer,
  panelHeightFor,
  type FoldAction,
  type FoldState,
  type Measures,
} from "./foldState";

const REM_PX = 16;
const TOP_BAR_PX = 56;
const FILTER_BAR_NARROW_PX = 108;
const FILTER_BAR_WIDE_PX = 64;

// La zona del mapa es lo que queda bajo la barra superior y, si está desplegada, bajo la barra de filtros
function measures(width: number, height: number, barFolded = false, remPx = REM_PX): Measures {
  const bar = barFolded ? 0 : width < 900 ? FILTER_BAR_NARROW_PX : FILTER_BAR_WIDE_PX;
  return {
    viewportWidth: width,
    viewportHeight: height,
    remPx,
    zoneHeight: height - TOP_BAR_PX - bar,
    controlsExtent: CONTROLS_EXTENT_PX,
  };
}

const covers = (width: number, height: number, barFolded = false, remPx = REM_PX) =>
  coversMapControls(measures(width, height, barFolded, remPx));

const OPEN: FoldState = { barFolded: false, panelFolded: false, covered: false };

function run(initial: FoldState, ...actions: FoldAction[]): FoldState {
  return actions.reduce(foldReducer, initial);
}

describe("panelHeightFor", () => {
  it("es el 40 % del alto de la ventana con un mínimo de 15 rem", () => {
    expect(panelHeightFor(667, REM_PX)).toBeCloseTo(266.8, 5);
    expect(panelHeightFor(375, REM_PX)).toBe(240);
    expect(panelHeightFor(600, REM_PX)).toBe(240);
    expect(panelHeightFor(1000, REM_PX)).toBe(400);
  });

  it("el mínimo sigue al tamaño de la rem", () => {
    expect(panelHeightFor(375, 20)).toBe(300);
  });

  it("index.css define la altura del panel como max(40dvh, 15rem)", () => {
    expect(indexCss).toMatch(/--panel-height:\s*max\(40dvh,\s*15rem\)/);
  });

  it("usa los mismos números que la altura del panel de index.css", () => {
    const found = /--panel-height:\s*max\((\d+(?:\.\d+)?)dvh,\s*(\d+(?:\.\d+)?)rem\)/.exec(indexCss);
    expect(found, "index.css debe definir --panel-height como max(Ndvh, Mrem)").not.toBeNull();
    const ratio = Number(found?.[1]) / 100;
    const minRem = Number(found?.[2]);
    for (const [height, remPx] of [[375, 16], [667, 16], [812, 16], [500, 20], [1000, 12]] as const) {
      expect(panelHeightFor(height, remPx)).toBeCloseTo(Math.max(ratio * height, minRem * remPx), 6);
    }
  });
});

describe("coversMapControls", () => {
  it("la extensión de los controles es la medida de la 008: 118 px", () => {
    expect(CONTROLS_EXTENT_PX).toBe(118);
  });

  it("375 × 667: no tapa (zona de 503 px, panel de 267 y quedan 385 libres)", () => {
    expect(covers(375, 667)).toBe(false);
  });

  it("667 × 375: tapa (zona de 211 px, panel de 240 y quedan 93 libres)", () => {
    expect(covers(667, 375)).toBe(true);
  });

  it("1280 × 800: no tapa", () => {
    expect(covers(1280, 800)).toBe(false);
  });

  it("desde 900 px de ancho nunca tapa, por baja que sea la ventana", () => {
    expect(covers(900, 300)).toBe(false);
    expect(covers(1280, 400)).toBe(false);
    expect(covers(1920, 200, true)).toBe(false);
  });

  it("por debajo de 900 px y con la barra desplegada, 521 px de alto tapan y 522 no", () => {
    expect(covers(899, 520)).toBe(true);
    expect(covers(899, 521)).toBe(true);
    expect(covers(899, 522)).toBe(false);
    expect(covers(899, 523)).toBe(false);
  });

  it("con la barra plegada el límite baja: 413 px de alto tapan y 414 no", () => {
    expect(covers(899, 413, true)).toBe(true);
    expect(covers(899, 414, true)).toBe(false);
  });

  it("de 414 a 521 px de alto tapa con la barra desplegada y no con la plegada", () => {
    for (const height of [414, 450, 500, 521]) {
      expect(covers(899, height, false), `barra desplegada, ${height} px`).toBe(true);
      expect(covers(899, height, true), `barra plegada, ${height} px`).toBe(false);
    }
  });

  it("desde 600 px de alto el panel mide el 40 % y no tapa con ninguna de las dos barras", () => {
    for (const height of [600, 667, 812, 1000]) {
      expect(covers(899, height, false), `barra desplegada, ${height} px`).toBe(false);
      expect(covers(899, height, true), `barra plegada, ${height} px`).toBe(false);
    }
  });

  it("899 y 900 px de ancho cambian de disposición con la misma altura", () => {
    expect(covers(899, 400)).toBe(true);
    expect(covers(900, 400)).toBe(false);
  });

  it("una rem mayor agranda el panel y puede hacerlo tapar", () => {
    expect(covers(375, 600, false, 16)).toBe(false);
    expect(covers(375, 600, false, 24)).toBe(true);
  });

  it("la extensión de los controles entra como parámetro", () => {
    expect(coversMapControls({ ...measures(899, 521), controlsExtent: CONTROLS_EXTENT_PX })).toBe(true);
    expect(coversMapControls({ ...measures(899, 521), controlsExtent: 0 })).toBe(false);
  });
});

describe("foldReducer", () => {
  it("start sin tapar deja la barra y el panel desplegados", () => {
    expect(foldReducer(OPEN, { type: "start", covers: false })).toEqual({
      barFolded: false,
      panelFolded: false,
      covered: false,
    });
  });

  it("start con tapar pliega el panel y deja la barra desplegada", () => {
    expect(foldReducer(OPEN, { type: "start", covers: true })).toEqual({
      barFolded: false,
      panelFolded: true,
      covered: true,
    });
  });

  it("a 667 × 375 el arranque deja el panel plegado y a 375 × 667 desplegado", () => {
    expect(foldReducer(OPEN, { type: "start", covers: covers(667, 375) }).panelFolded).toBe(true);
    expect(foldReducer(OPEN, { type: "start", covers: covers(375, 667) }).panelFolded).toBe(false);
  });

  it("toggleBar alterna solo la barra", () => {
    const folded = foldReducer(OPEN, { type: "toggleBar" });
    expect(folded).toEqual({ barFolded: true, panelFolded: false, covered: false });
    expect(foldReducer(folded, { type: "toggleBar" })).toEqual(OPEN);
  });

  it("togglePanel alterna solo el panel", () => {
    const folded = foldReducer(OPEN, { type: "togglePanel" });
    expect(folded).toEqual({ barFolded: false, panelFolded: true, covered: false });
    expect(foldReducer(folded, { type: "togglePanel" })).toEqual(OPEN);
  });

  it("no muta el estado que recibe", () => {
    const frozen = Object.freeze({ ...OPEN });
    const actions: FoldAction[] = [
      { type: "start", covers: true },
      { type: "toggleBar" },
      { type: "togglePanel" },
      { type: "zoneResized", covers: true },
      { type: "reset", covers: true },
    ];
    for (const action of actions) {
      const next = foldReducer(frozen, action);
      expect(next).not.toBe(frozen);
      expect(frozen).toEqual(OPEN);
    }
  });

  describe("zoneResized", () => {
    it("de no tapar a tapar, con el panel desplegado, lo pliega", () => {
      expect(foldReducer(OPEN, { type: "zoneResized", covers: true })).toEqual({
        barFolded: false,
        panelFolded: true,
        covered: true,
      });
    });

    it("de no tapar a tapar, con el panel ya plegado, lo deja plegado y anota que tapa", () => {
      const state: FoldState = { barFolded: false, panelFolded: true, covered: false };
      expect(foldReducer(state, { type: "zoneResized", covers: true })).toEqual({
        barFolded: false,
        panelFolded: true,
        covered: true,
      });
    });

    it("si el panel ya tapaba porque el visitante lo desplegó, seguir tapando no lo pliega", () => {
      const state: FoldState = { barFolded: false, panelFolded: false, covered: true };
      expect(foldReducer(state, { type: "zoneResized", covers: true })).toEqual(state);
    });

    it("de tapar a no tapar no despliega el panel", () => {
      const state: FoldState = { barFolded: false, panelFolded: true, covered: true };
      expect(foldReducer(state, { type: "zoneResized", covers: false })).toEqual({
        barFolded: false,
        panelFolded: true,
        covered: false,
      });
    });

    it("de no tapar a no tapar no cambia nada", () => {
      expect(foldReducer(OPEN, { type: "zoneResized", covers: false })).toEqual(OPEN);
    });

    it("no toca la barra", () => {
      const state: FoldState = { barFolded: true, panelFolded: false, covered: false };
      expect(foldReducer(state, { type: "zoneResized", covers: true }).barFolded).toBe(true);
    });
  });

  it("899 × 450: desplegar la barra pliega el panel y volver a plegarla no lo despliega", () => {
    const width = 899;
    const height = 450;
    // La barra arranca desplegada y el panel taparía: empieza plegado
    let state = foldReducer(OPEN, { type: "start", covers: covers(width, height, false) });
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: true });

    // El visitante pliega la barra: la zona crece y el panel ya no taparía
    state = run(
      state,
      { type: "toggleBar" },
      { type: "zoneResized", covers: covers(width, height, true) },
    );
    expect(state).toEqual({ barFolded: true, panelFolded: true, covered: false });

    // Con la barra plegada despliega el panel, que cabe
    state = foldReducer(state, { type: "togglePanel" });
    expect(state).toEqual({ barFolded: true, panelFolded: false, covered: false });

    // Desplegar la barra encoge la zona y el panel pasaría a tapar un control: se pliega
    state = run(
      state,
      { type: "toggleBar" },
      { type: "zoneResized", covers: covers(width, height, false) },
    );
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: true });

    // Volver a plegar la barra no despliega el panel
    state = run(
      state,
      { type: "toggleBar" },
      { type: "zoneResized", covers: covers(width, height, true) },
    );
    expect(state).toEqual({ barFolded: true, panelFolded: true, covered: false });
  });

  it("girar de 375 × 667 a 667 × 375 con el panel desplegado lo pliega, y al volver sigue plegado", () => {
    let state = foldReducer(OPEN, { type: "start", covers: covers(375, 667) });
    expect(state.panelFolded).toBe(false);
    state = foldReducer(state, { type: "zoneResized", covers: covers(667, 375) });
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: true });
    state = foldReducer(state, { type: "zoneResized", covers: covers(375, 667) });
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: false });
  });

  it("un panel desplegado por el visitante a 667 × 375 no se pliega si un cambio de tamaño lo sigue tapando", () => {
    let state = foldReducer(OPEN, { type: "start", covers: covers(667, 375) });
    state = foldReducer(state, { type: "togglePanel" });
    expect(state.panelFolded).toBe(false);
    state = foldReducer(state, { type: "zoneResized", covers: covers(667, 374) });
    expect(state.panelFolded).toBe(false);
  });

  it("pulsaciones rápidas: queda la paridad de cada pieza y nada más cambia", () => {
    const bar: FoldAction = { type: "toggleBar" };
    const panel: FoldAction = { type: "togglePanel" };
    expect(run(OPEN, ...Array<FoldAction>(7).fill(bar)).barFolded).toBe(true);
    expect(run(OPEN, ...Array<FoldAction>(8).fill(bar)).barFolded).toBe(false);
    const mixed = run(OPEN, bar, panel, panel, bar, panel, bar, panel, panel, panel, bar);
    // Cuatro pulsaciones de la barra y seis del panel: las dos vuelven a desplegadas
    expect(mixed).toEqual({ barFolded: false, panelFolded: false, covered: false });
    const odd = run(OPEN, bar, panel, panel, panel);
    expect(odd).toEqual({ barFolded: true, panelFolded: true, covered: false });
  });

  it("reset vuelve al estado de un arranque nuevo aunque hubiera piezas plegadas", () => {
    const folded: FoldState = { barFolded: true, panelFolded: true, covered: true };
    expect(foldReducer(folded, { type: "reset", covers: false })).toEqual(OPEN);
    expect(foldReducer(folded, { type: "reset", covers: true })).toEqual({
      barFolded: false,
      panelFolded: true,
      covered: true,
    });
  });
});
