import { suggestionSchema } from "../api/municipalities";
import { CATEGORY_CHIPS } from "./categories";
import type { FilterState } from "./filters";
import { INITIAL_PLACE_STATE, type PlaceSearchState, type PlaceSuggestion } from "./placeSearch";

const MAX_TEXT_LENGTH = 64;

export type Arrival = {
  text: string;
  category: string | null;
  place: PlaceSuggestion | null;
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

// Cada pieza se valida sola: una inválida se ignora y las demás se aplican
export function parseArrival(raw: unknown): Arrival {
  if (!isRecord(raw)) return { text: "", category: null, place: null };
  const { text, category, place } = raw;
  const parsedPlace = suggestionSchema.safeParse(place);
  return {
    text: typeof text === "string" && [...text].length <= MAX_TEXT_LENGTH ? text : "",
    category: CATEGORY_CHIPS.find((chip) => chip === category) ?? null,
    place: parsedPlace.success ? parsedPlace.data : null,
  };
}

export function arrivalFilters(arrival: Arrival): FilterState {
  return { text: arrival.text, category: arrival.category };
}

// Con lugar, el campo lo enseña ya elegido y con la lista cerrada: no se reabre hasta que se edite el texto
export function arrivalPlaceState(arrival: Arrival): PlaceSearchState {
  return arrival.place ? { ...INITIAL_PLACE_STATE, text: arrival.place.name, chosen: true } : INITIAL_PLACE_STATE;
}
