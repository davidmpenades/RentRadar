import { suggestionSchema } from "../api/municipalities";
import { CATEGORY_CHIPS } from "./categories";
import type { FilterState } from "./filters";
import type { PlaceSuggestion } from "./placeSearch";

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
