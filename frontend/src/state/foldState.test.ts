import { describe, expect, it } from "vitest";

import indexCss from "../styles/index.css?raw";
import {
  CONTROLS_EXTENT_PX,
  coversMapControls,
  foldReducer,
  measuresFrom,
  panelHeightFor,
  shouldFocusPanelButton,
  shouldResetFolds,
  type PageReadings,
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

// Lo que lee la página: el tamaño de la ventana, el cuerpo de letra de la raíz y la altura de la zona del mapa
function readings(width: number, height: number, barFolded = false, rootFontSize = "16px"): PageReadings {
  return { innerWidth: width, innerHeight: height, rootFontSize, zoneHeight: measures(width, height, barFolded).zoneHeight };
}
const coversWhenRead = (page: PageReadings) => coversMapControls(measuresFrom(page));

describe("measuresFrom: de lo que lee la página a las medidas de la regla", () => {
  it("pasa tal cual el tamaño de la ventana y la altura de la zona, con los 118 px de los controles", () => {
    expect(measuresFrom(readings(667, 375))).toEqual({
      viewportWidth: 667,
      viewportHeight: 375,
      remPx: 16,
      zoneHeight: 211,
      controlsExtent: 118,
    });
  });

  it.each([
    ["16px", 16],
    ["20px", 20],
    ["12.5px", 12.5],
  ])("el tamaño de la rem sale del cuerpo de letra de la raíz (%s)", (rootFontSize, remPx) => {
    expect(measuresFrom(readings(375, 667, false, rootFontSize)).remPx).toBe(remPx);
  });

  it("la altura de la zona es la leída, no la que saldría de la ventana", () => {
    const page = { ...readings(375, 667), zoneHeight: 300 };
    expect(measuresFrom(page).zoneHeight).toBe(300);
  });
});

describe("arranque con lo que lee la página", () => {
  it.each([
    { width: 375, height: 667, folded: false },
    { width: 667, height: 375, folded: true },
    { width: 1280, height: 800, folded: false },
    { width: 899, height: 521, folded: true },
    { width: 899, height: 522, folded: false },
    { width: 900, height: 200, folded: false },
  ])("a $width × $height el panel empieza plegado = $folded y la barra desplegada", ({ width, height, folded }) => {
    const state = foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(width, height)) });
    expect(state).toEqual({ barFolded: false, panelFolded: folded, covered: folded });
  });

  it("una rem de 20 px agranda el panel de 240 a 300 px y lo hace tapar a 375 × 540 (quedan 258 libres)", () => {
    expect(coversWhenRead(readings(375, 540, false, "16px"))).toBe(false);
    expect(coversWhenRead(readings(375, 540, false, "20px"))).toBe(true);
  });

  it("girar de 375 × 667 a 667 × 375 y volver, con lo leído en cada tamaño", () => {
    let state = foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(375, 667)) });
    state = foldReducer(state, { type: "zoneResized", covers: coversWhenRead(readings(667, 375)) });
    expect(state.panelFolded).toBe(true);
    state = foldReducer(state, { type: "zoneResized", covers: coversWhenRead(readings(375, 667)) });
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: false });
  });

  it("desplegado a mano a 667 × 375, pasar a 667 × 374 no lo pliega", () => {
    let state = foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(667, 375)) });
    state = foldReducer(state, { type: "togglePanel" });
    state = foldReducer(state, { type: "zoneResized", covers: coversWhenRead(readings(667, 374)) });
    expect(state).toEqual({ barFolded: false, panelFolded: false, covered: true });
  });

  it("899 × 450 con lo leído: plegar la barra, desplegar el panel y desplegar la barra otra vez lo pliega", () => {
    // Con la barra plegada la zona crece y el panel cabe; al desplegar la barra la zona vuelve a encogerse
    let state = foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(899, 450)) });
    state = run(
      state,
      { type: "toggleBar" },
      { type: "zoneResized", covers: coversWhenRead(readings(899, 450, true)) },
      { type: "togglePanel" },
      { type: "toggleBar" },
      { type: "zoneResized", covers: coversWhenRead(readings(899, 450, false)) },
    );
    expect(state).toEqual({ barFolded: false, panelFolded: true, covered: true });
  });
});

describe("shouldResetFolds: cuándo vuelve el estado inicial tras un fallo del estilo", () => {
  it("al mostrar la página, con el estilo sin fallar, no reinicia: ya arranca la página", () => {
    expect(shouldResetFolds(false, false)).toBe(false);
  });

  it("cuando el estilo falla no reinicia: no hay círculos que devolver", () => {
    expect(shouldResetFolds(false, true)).toBe(false);
  });

  it("mientras el estilo sigue fallido no reinicia", () => {
    expect(shouldResetFolds(true, true)).toBe(false);
  });

  it("cuando el reintento quita el fallo reinicia", () => {
    expect(shouldResetFolds(true, false)).toBe(true);
  });
});

describe("reinicio tras el reintento del estilo", () => {
  // Con el estilo fallido la barra no está montada y la zona del mapa mide más; al reintentar vuelve y se lee con ella
  function failAndRetry(width: number, height: number, ...userActions: FoldAction[]): FoldState {
    let state = foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(width, height)) });
    state = run(state, ...userActions);
    state = foldReducer(state, { type: "zoneResized", covers: coversWhenRead(readings(width, height, true)) });
    return foldReducer(state, { type: "reset", covers: coversWhenRead(readings(width, height, false)) });
  }
  const bar: FoldAction = { type: "toggleBar" };
  const panel: FoldAction = { type: "togglePanel" };

  it.each([
    { width: 375, height: 667, expected: { barFolded: false, panelFolded: false, covered: false } },
    { width: 667, height: 375, expected: { barFolded: false, panelFolded: true, covered: true } },
    { width: 1280, height: 800, expected: { barFolded: false, panelFolded: false, covered: false } },
    { width: 899, height: 450, expected: { barFolded: false, panelFolded: true, covered: true } },
  ])("a $width × $height, con la barra y el panel plegados antes del fallo, queda el estado de un arranque nuevo", ({ width, height, expected }) => {
    const state = failAndRetry(width, height, bar, panel);
    expect(state).toEqual(expected);
    expect(state).toEqual(foldReducer(OPEN, { type: "start", covers: coversWhenRead(readings(width, height)) }));
  });

  it("a 667 × 375, con el panel desplegado a mano antes del fallo, vuelve plegado", () => {
    expect(failAndRetry(667, 375, panel)).toEqual({ barFolded: false, panelFolded: true, covered: true });
  });

  it("a 899 × 450 las lecturas de la zona sin barra darían otro estado: el reinicio las toma con la barra de vuelta", () => {
    expect(coversWhenRead(readings(899, 450, true))).toBe(false);
    expect(coversWhenRead(readings(899, 450, false))).toBe(true);
    expect(failAndRetry(899, 450).panelFolded).toBe(true);
  });
});

describe("shouldFocusPanelButton: el foco pasa al círculo si el panel se pliega con el foco dentro", () => {
  const unfolded: FoldState = { barFolded: false, panelFolded: false, covered: false };

  it("el panel desplegado pasa a tapar y el foco estaba dentro: sí", () => {
    expect(shouldFocusPanelButton(unfolded, true, true)).toBe(true);
  });

  it("el foco estaba fuera del panel: no", () => {
    expect(shouldFocusPanelButton(unfolded, true, false)).toBe(false);
  });

  it("el panel sigue sin tapar: no se pliega y el foco se queda donde está", () => {
    expect(shouldFocusPanelButton(unfolded, false, true)).toBe(false);
  });

  it("el panel ya estaba plegado: no hay nada dentro que perder", () => {
    expect(shouldFocusPanelButton({ ...unfolded, panelFolded: true }, true, true)).toBe(false);
  });

  it("el panel ya tapaba porque el visitante lo desplegó: no se pliega y el foco se queda", () => {
    expect(shouldFocusPanelButton({ ...unfolded, covered: true }, true, true)).toBe(false);
  });

  it("coincide con el reductor: solo se mueve el foco cuando zoneResized pliega un panel que estaba desplegado", () => {
    const bools = [false, true];
    for (const barFolded of bools) {
      for (const panelFolded of bools) {
        for (const covered of bools) {
          for (const nowCovers of bools) {
            const state: FoldState = { barFolded, panelFolded, covered };
            const after = foldReducer(state, { type: "zoneResized", covers: nowCovers });
            const foldedNow = !state.panelFolded && after.panelFolded;
            expect(shouldFocusPanelButton(state, nowCovers, true), JSON.stringify({ state, nowCovers })).toBe(foldedNow);
          }
        }
      }
    }
  });
});

