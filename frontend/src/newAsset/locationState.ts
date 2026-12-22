import type { GeoPoint } from "../map/geodesy";
import type { PlaceSuggestion } from "../search/placeSearch";

// El punto exacto vive solo en este estado: ni dirección, ni almacenamiento, ni consola
export type LocationState = {
  municipality: PlaceSuggestion | null;
  point: GeoPoint | null;
  // Cuántas veces se ha fijado en el mapa: cada una se vuelve a anunciar
  pins: number;
  mapFailed: boolean;
};

export type LocationAction =
  | { type: "chosen"; municipality: PlaceSuggestion }
  | { type: "cleared" }
  | { type: "pinned"; point: GeoPoint }
  | { type: "mapFailed" };

export const INITIAL_LOCATION: LocationState = { municipality: null, point: null, pins: 0, mapFailed: false };

// Seis decimales son unos diez centímetros: más precisión no dice nada
const round = (value: number) => Math.round(value * 1_000_000) / 1_000_000;

export function locationReducer(state: LocationState, action: LocationAction): LocationState {
  switch (action.type) {
    case "chosen": {
      const { latitude, longitude } = action.municipality;
      return { ...state, municipality: action.municipality, point: { latitude, longitude }, pins: 0 };
    }
    case "cleared":
      return { ...state, municipality: null, point: null, pins: 0 };
    case "pinned":
      if (state.municipality === null) return state;
      return { ...state, point: { latitude: round(action.point.latitude), longitude: round(action.point.longitude) }, pins: state.pins + 1 };
    case "mapFailed":
      return { ...state, mapFailed: true };
  }
}
