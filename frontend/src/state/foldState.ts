// Alto de la fila de controles de MapLibre (atribución, zoom) medido en la 008
export const CONTROLS_EXTENT_PX = 118;

// Desde este ancho el panel es una columna a un lado y no puede tapar los controles
const COLUMN_LAYOUT_MIN_WIDTH_PX = 900;
const PANEL_HEIGHT_RATIO = 0.4;
const PANEL_MIN_HEIGHT_REM = 15;

export type Measures = {
  viewportWidth: number;
  viewportHeight: number;
  remPx: number;
  zoneHeight: number;
  controlsExtent: number;
};

export type FoldState = {
  barFolded: boolean;
  panelFolded: boolean;
  // Si el panel desplegado taparía un control con las últimas medidas
  covered: boolean;
};

export type FoldAction =
  | { type: "start"; covers: boolean }
  | { type: "toggleBar" }
  | { type: "togglePanel" }
  | { type: "openPanel" }
  | { type: "zoneResized"; covers: boolean }
  | { type: "reset"; covers: boolean };

// Misma fórmula que --panel-height de index.css; un test las compara
export function panelHeightFor(viewportHeight: number, remPx: number): number {
  return Math.max(PANEL_HEIGHT_RATIO * viewportHeight, PANEL_MIN_HEIGHT_REM * remPx);
}

export function coversMapControls(measures: Measures): boolean {
  if (measures.viewportWidth >= COLUMN_LAYOUT_MIN_WIDTH_PX) return false;
  const panelHeight = panelHeightFor(measures.viewportHeight, measures.remPx);
  return panelHeight > measures.zoneHeight - measures.controlsExtent;
}

// Lo que la página lee del navegador para decidir si el panel tapa un control
export type PageReadings = {
  innerWidth: number;
  innerHeight: number;
  rootFontSize: string;
  zoneHeight: number;
};

export function measuresFrom(page: PageReadings): Measures {
  return {
    viewportWidth: page.innerWidth,
    viewportHeight: page.innerHeight,
    remPx: Number.parseFloat(page.rootFontSize),
    zoneHeight: page.zoneHeight,
    controlsExtent: CONTROLS_EXTENT_PX,
  };
}

// El foco pasa al círculo antes de que el panel se pliegue con el foco dentro, o caería en body
export function shouldFocusPanelButton(state: FoldState, covers: boolean, focusInsidePanel: boolean): boolean {
  return focusInsidePanel && !state.panelFolded && !state.covered && covers;
}

// Los círculos vuelven con el estado de un arranque nuevo cuando el reintento quita el fallo del estilo
export function shouldResetFolds(styleWasFailed: boolean, styleFailed: boolean): boolean {
  return styleWasFailed && !styleFailed;
}

function initialState(covers: boolean): FoldState {
  return { barFolded: false, panelFolded: covers, covered: covers };
}

export function foldReducer(state: FoldState, action: FoldAction): FoldState {
  switch (action.type) {
    case "start":
    case "reset":
      return initialState(action.covers);
    case "toggleBar":
      return { ...state, barFolded: !state.barFolded };
    case "togglePanel":
      return { ...state, panelFolded: !state.panelFolded };
    case "openPanel":
      return { ...state, panelFolded: false };
    case "zoneResized": {
      // Solo pliega cuando pasa de no tapar a tapar; nunca despliega
      const startsCovering = !state.covered && action.covers;
      return { ...state, panelFolded: state.panelFolded || startsCovering, covered: action.covers };
    }
  }
}
