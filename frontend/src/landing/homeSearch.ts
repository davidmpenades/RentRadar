import type { PlaceSuggestion, PlaceSearchState } from "../search/placeSearch";

// En la página de inicio no hay mapa: siempre «está listo» y centrar solo recuerda el lugar elegido
export function homePlaceBridge(remember: (place: PlaceSuggestion) => void) {
  return { isMapReady: () => true, onCenter: remember };
}

// Editar o borrar el campo deja el estado sin elegir: el lugar recordado deja de valer
export function chosenPlace(state: PlaceSearchState, remembered: PlaceSuggestion | null): PlaceSuggestion | null {
  return state.chosen ? remembered : null;
}
