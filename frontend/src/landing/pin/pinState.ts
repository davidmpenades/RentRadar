export type PinState = {
  endless: boolean;
  paused: boolean;
  onScreen: boolean;
  pageHidden: boolean;
};

export type PinEvent =
  | { type: "start" }
  | { type: "toggle" }
  | { type: "seen"; onScreen: boolean }
  | { type: "pageVisibility"; hidden: boolean };

// No corre hasta que se mide que el pin se ve
export const INITIAL_PIN_STATE: PinState = { endless: false, paused: false, onScreen: false, pageHidden: false };

export function pinReducer(state: PinState, event: PinEvent): PinState {
  switch (event.type) {
    case "start":
      return state.endless ? state : { ...state, endless: true };
    case "toggle":
      return state.endless ? { ...state, paused: !state.paused } : state;
    case "seen":
      return state.onScreen === event.onScreen ? state : { ...state, onScreen: event.onScreen };
    case "pageVisibility":
      return state.pageHidden === event.hidden ? state : { ...state, pageHidden: event.hidden };
  }
}

export const isMoving = ({ endless, paused, onScreen, pageHidden }: PinState): boolean =>
  endless && !paused && onScreen && !pageHidden;

export const showsToggle = ({ endless }: PinState): boolean => endless;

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
