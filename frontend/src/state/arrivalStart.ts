import type { PlaceSuggestion } from "../search/placeSearch";
import type { PlaceUserEvent } from "../search/usePlaceSuggestions";

export type ArrivalAction = { kind: "center"; place: PlaceSuggestion } | { kind: "requestNow" };

// Con lugar, centrar basta: los bienes los pide el fin de ese movimiento. Sin lugar, se piden ya. El lugar se aplica una vez
export function arrivalOnReady(pending: PlaceSuggestion | null): { pending: null; action: ArrivalAction } {
  return { pending: null, action: pending ? { kind: "center", place: pending } : { kind: "requestNow" } };
}

// Quien edita o borra el campo antes de que cargue el mapa ya no quiere ese lugar
export function arrivalOnPlaceEvent(pending: PlaceSuggestion | null, event: PlaceUserEvent): PlaceSuggestion | null {
  return event.type === "edited" || event.type === "clear" ? null : pending;
}
