import type { FilterState } from "../search/filters";
import type { PlaceSearchState, PlaceSuggestion } from "../search/placeSearch";
import type { PlaceUserEvent } from "../search/usePlaceSuggestions";

// Lo que viaja al mapa: cada pieza solo si está puesta
export type HomeSearch = { text?: string; category?: string; place?: PlaceSuggestion };

export type Submission = { kind: "go"; search: HomeSearch } | { kind: "chooseFromList" };

type SubmissionInput = {
  filters: FilterState;
  placeState: PlaceSearchState;
  remembered: PlaceSuggestion | null;
};

// En la página de inicio no hay mapa: siempre «está listo» y centrar solo recuerda el lugar elegido
export function homePlaceBridge(remember: (place: PlaceSuggestion) => void) {
  return { isMapReady: () => true, onCenter: remember };
}

// Editar o borrar el campo deja el estado sin elegir: el lugar recordado deja de valer
export function chosenPlace(state: PlaceSearchState, remembered: PlaceSuggestion | null): PlaceSuggestion | null {
  return state.chosen ? remembered : null;
}

// Un texto en «¿Dónde?» que no se eligió de la lista no es un lugar: no se navega con él
export function searchSubmission({ filters, placeState, remembered }: SubmissionInput): Submission {
  const place = chosenPlace(placeState, remembered);
  if (placeState.text.trim() !== "" && place === null) return { kind: "chooseFromList" };
  const text = filters.text.trim();
  return {
    kind: "go",
    search: {
      ...(text === "" ? {} : { text }),
      ...(filters.category === null ? {} : { category: filters.category }),
      ...(place === null ? {} : { place }),
    },
  };
}

// El aviso se quita al editar o al borrar el campo; elegir una opción lo oculta porque ya hay lugar elegido
export function placeWarningAfter(warned: boolean, event: PlaceUserEvent): boolean {
  return event.type === "edited" || event.type === "clear" ? false : warned;
}
