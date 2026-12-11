import type { FailureKind } from "../api/publicAssets";
import type { components } from "../api/schema.gen";
import { isCircleVisible, uniqueCircles, type Circle } from "../map/circles";
import type { RequestOutcome } from "../map/loadAssets";

type PublicAsset = components["schemas"]["PublicAsset"];

type LoadedRequest = Extract<RequestOutcome, { kind: "loaded" }>;

// Único estado de la petición: el panel y los círculos del mapa se derivan de él.
// loading conserva la última respuesta cargada solo para que los círculos no parpadeen al mover
export type RequestState = { kind: "loading"; previous: LoadedRequest | null } | RequestOutcome;

export const INITIAL_REQUEST: RequestState = { kind: "loading", previous: null };

// Un fallo o un cuadro sin pedir descartan la respuesta anterior: ahí no debe haber círculos
export function startLoading(current: RequestState): RequestState {
  if (current.kind === "loaded") return { kind: "loading", previous: current };
  return { kind: "loading", previous: current.kind === "loading" ? current.previous : null };
}

function loadedRequest(request: RequestState): LoadedRequest | null {
  if (request.kind === "loaded") return request;
  return request.kind === "loading" ? request.previous : null;
}

export type ViewState =
  | { kind: "loading" }
  | { kind: "results"; cards: readonly PublicAsset[]; incomplete: boolean; filtered: boolean }
  | { kind: "selection"; cards: readonly PublicAsset[] }
  | { kind: "empty"; canReset: boolean; filtered: boolean }
  | { kind: "zoomIn"; canReset: boolean }
  | { kind: "error"; failure: FailureKind | "unexpected" }
  | { kind: "styleError" };

type ViewStateInput = {
  styleFailed: boolean;
  request: RequestState;
  atInitialView: boolean;
  filtersActive: boolean;
  // Los bienes del punto pulsado en el mapa, o null
  selection: readonly string[] | null;
};

// Una tarjeta por cada bien de la respuesta, en su orden, cuyo círculo toca la zona visible del momento de pedir
function cardsOf(request: LoadedRequest): PublicAsset[] {
  const { list, visibleBounds } = request;
  return list.results.filter((asset) =>
    isCircleVisible(
      { latitude: asset.latitude, longitude: asset.longitude, radius: asset.privacy_radius },
      visibleBounds,
    ),
  );
}

// De la selección salen los que siguen en la respuesta, aunque su círculo ya no toque la zona visible
function selectionCards(request: LoadedRequest, selection: readonly string[] | null): PublicAsset[] {
  if (selection === null) return [];
  return request.list.results.filter((asset) => selection.includes(asset.public_id));
}

export function viewState({
  styleFailed,
  request,
  atInitialView,
  filtersActive,
  selection,
}: ViewStateInput): ViewState {
  if (styleFailed) return { kind: "styleError" };
  const canReset = !atInitialView;
  switch (request.kind) {
    case "loading":
      return { kind: "loading" };
    case "notRequested":
      return { kind: "zoomIn", canReset };
    case "failed":
      return { kind: "error", failure: request.failure };
    case "loaded": {
      const selected = selectionCards(request, selection);
      if (selected.length > 0) return { kind: "selection", cards: selected };
      const cards = cardsOf(request);
      return cards.length === 0
        ? { kind: "empty", canReset, filtered: filtersActive }
        : { kind: "results", cards, incomplete: request.list.incomplete, filtered: filtersActive };
    }
  }
}

// Todos los bienes de la respuesta cargada, aunque no tengan tarjeta; durante loading, los de la última
export function loadedAssets(request: RequestState): readonly PublicAsset[] {
  return loadedRequest(request)?.list.results ?? [];
}

export function requestCircles(request: RequestState): Circle[] {
  return uniqueCircles(loadedAssets(request));
}

// Cada resultado deja de la selección solo lo que sigue en la respuesta; sin respuesta válida o sin ninguno, se deshace
export function pruneSelection(selection: readonly string[] | null, outcome: RequestState): readonly string[] | null {
  if (selection === null || outcome.kind === "loading") return selection;
  if (outcome.kind !== "loaded") return null;
  const present = new Set(outcome.list.results.map((asset) => asset.public_id));
  const kept = selection.filter((id) => present.has(id));
  return kept.length > 0 ? kept : null;
}
