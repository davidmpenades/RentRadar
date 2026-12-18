export type PinState = {
  mode: "image" | "loading" | "3d";
  paused: boolean;
  onScreen: boolean;
  pageHidden: boolean;
};

export type PinEvent =
  | { type: "start" }
  | { type: "firstFrame" }
  | { type: "failed" }
  | { type: "toggle" }
  | { type: "seen"; onScreen: boolean }
  | { type: "pageVisibility"; hidden: boolean };

// No se dibuja hasta que se mide que el pin se ve
export const INITIAL_PIN_STATE: PinState = { mode: "image", paused: false, onScreen: false, pageHidden: false };

export function pinReducer(state: PinState, event: PinEvent): PinState {
  switch (event.type) {
    case "start":
      return state.mode === "image" ? { ...state, mode: "loading" } : state;
    case "firstFrame":
      return state.mode === "loading" ? { ...state, mode: "3d" } : state;
    case "failed":
      return { ...state, mode: "image", paused: false };
    case "toggle":
      return state.mode === "3d" ? { ...state, paused: !state.paused } : state;
    case "seen":
      return state.onScreen === event.onScreen ? state : { ...state, onScreen: event.onScreen };
    case "pageVisibility":
      return state.pageHidden === event.hidden ? state : { ...state, pageHidden: event.hidden };
  }
}

export const isDrawing = ({ mode, paused, onScreen, pageHidden }: PinState): boolean =>
  mode === "3d" && !paused && onScreen && !pageHidden;

export const showsToggle = ({ mode }: PinState): boolean => mode === "3d";

type PinView = {
  pinTop: number;
  pinBottom: number;
  viewTop: number;
  viewBottom: number;
  sheetTop: number;
  faded: boolean;
};

// Verdadero si una franja del pin queda dentro del contenedor y sobre la hoja, y el contenido no está desvanecido
export function pinOnScreen({ pinTop, pinBottom, viewTop, viewBottom, sheetTop, faded }: PinView): boolean {
  if (faded) return false;
  const top = Math.max(pinTop, viewTop);
  const bottom = Math.min(pinBottom, viewBottom, sheetTop);
  return bottom > top;
}
