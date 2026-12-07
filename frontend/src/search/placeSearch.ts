import { es } from "../i18n/es";

const MIN_QUERY_LENGTH = 2;
const MAX_QUERY_LENGTH = 64;

// Las mismas categorías Unicode que rechaza la API pública de municipios
const INVISIBLE = /[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{Cs}\p{Co}]/gu;

export type PlaceSuggestion = {
  ine_code: string;
  name: string;
  province: string;
  latitude: number;
  longitude: number;
  area_hectares: number;
};

export type PlaceFailure = { kind: "failed" } | { kind: "throttled"; retryAfterSeconds: number };

export type PlaceSearchPhase = "idle" | "pending" | "results" | "empty" | "throttled" | "failed" | "mapUnavailable";

export type PlaceSearchState = {
  // Lo que muestra el campo, sin recortar
  text: string;
  // El texto recortado si vale para buscar
  query: string | null;
  phase: PlaceSearchPhase;
  open: boolean;
  results: PlaceSuggestion[];
  attribution: string;
  activeIndex: number | null;
  // Intro con la petición pendiente: elige la primera opción al llegar la respuesta
  pickWhenReady: boolean;
  // Tras elegir, nada reabre la lista hasta que se edite el texto
  chosen: boolean;
  retryAfterSeconds: number | null;
};

export type PlaceSearchEvent =
  | { type: "edited"; raw: string }
  | { type: "responded"; query: string; results: PlaceSuggestion[]; attribution: string; mapReady: boolean }
  | { type: "failed"; query: string; failure: PlaceFailure }
  | { type: "arrowDown" }
  | { type: "arrowUp" }
  | { type: "enter"; mapReady: boolean }
  | { type: "choose"; index: number; mapReady: boolean }
  | { type: "close" }
  | { type: "clear" }
  | { type: "retry" };

export type PlaceSearchEffect =
  | { type: "schedule" }
  | { type: "runNow" }
  | { type: "cancel" }
  | { type: "center"; suggestion: PlaceSuggestion };

export type PlaceStatus =
  | { kind: "searching" }
  | { kind: "count"; count: number }
  | { kind: "empty" }
  | { kind: "throttled"; seconds: number }
  | { kind: "failed" }
  | { kind: "mapUnavailable" };

type Transition = { state: PlaceSearchState; effects: PlaceSearchEffect[] };

export const INITIAL_PLACE_STATE: PlaceSearchState = {
  text: "",
  query: null,
  phase: "idle",
  open: false,
  results: [],
  attribution: "",
  activeIndex: null,
  pickWhenReady: false,
  chosen: false,
  retryAfterSeconds: null,
};

export function stripInvisible(raw: string): string {
  return raw.replace(INVISIBLE, "");
}

export function placeQuery(text: string): string | null {
  const trimmed = text.trim();
  const length = [...trimmed].length;
  return length >= MIN_QUERY_LENGTH && length <= MAX_QUERY_LENGTH ? trimmed : null;
}

const unchanged = (state: PlaceSearchState): Transition => ({ state, effects: [] });

// Con opciones a la vista: con resultados o con el mapa sin cargar, que las deja puestas
const hasOptions = (state: PlaceSearchState) =>
  state.open && state.results.length > 0 && (state.phase === "results" || state.phase === "mapUnavailable");

function closed(state: PlaceSearchState): PlaceSearchState {
  return { ...state, phase: "idle", open: false, results: [], activeIndex: null, pickWhenReady: false, retryAfterSeconds: null };
}

function choose(state: PlaceSearchState, index: number, mapReady: boolean): Transition {
  const picked = state.results[index];
  if (!picked) return unchanged(state);
  if (!mapReady) {
    return { state: { ...state, phase: "mapUnavailable", open: true, pickWhenReady: false }, effects: [] };
  }
  return {
    state: { ...closed(state), text: picked.name, query: null, chosen: true },
    effects: [{ type: "cancel" }, { type: "center", suggestion: picked }],
  };
}

function edited(state: PlaceSearchState, raw: string): Transition {
  const text = stripInvisible(raw);
  const query = placeQuery(text);
  const base = { ...state, text, query, chosen: false, pickWhenReady: false, activeIndex: null, retryAfterSeconds: null };
  if (query === null) return { state: closed(base), effects: [{ type: "cancel" }] };
  // Cada edición corta la petición anterior al momento; abortarla no devuelve el cupo del límite de tasa
  return { state: { ...base, phase: "pending", open: true }, effects: [{ type: "cancel" }, { type: "schedule" }] };
}

function responded(state: PlaceSearchState, event: Extract<PlaceSearchEvent, { type: "responded" }>): Transition {
  if (state.phase !== "pending" || event.query !== state.query) return unchanged(state);
  const received: PlaceSearchState = {
    ...state,
    phase: event.results.length > 0 ? "results" : "empty",
    open: true,
    results: event.results,
    attribution: event.attribution,
    activeIndex: null,
  };
  if (!state.pickWhenReady) return { state: received, effects: [] };
  if (event.results.length === 0) return { state: { ...received, pickWhenReady: false }, effects: [] };
  return choose({ ...received, pickWhenReady: false }, 0, event.mapReady);
}

function failed(state: PlaceSearchState, event: Extract<PlaceSearchEvent, { type: "failed" }>): Transition {
  if (state.phase !== "pending" || event.query !== state.query) return unchanged(state);
  const throttled = event.failure.kind === "throttled";
  return {
    state: {
      ...state,
      phase: throttled ? "throttled" : "failed",
      open: true,
      results: [],
      activeIndex: null,
      pickWhenReady: false,
      retryAfterSeconds: event.failure.kind === "throttled" ? event.failure.retryAfterSeconds : null,
    },
    effects: [],
  };
}

function move(state: PlaceSearchState, step: 1 | -1): Transition {
  if (!hasOptions(state)) return unchanged(state);
  const last = state.results.length - 1;
  const from = state.activeIndex;
  const next = from === null ? (step === 1 ? 0 : last) : Math.min(last, Math.max(0, from + step));
  return { state: { ...state, activeIndex: next }, effects: [] };
}

function enter(state: PlaceSearchState, mapReady: boolean): Transition {
  if (!state.open) return unchanged(state);
  if (state.activeIndex !== null) return choose(state, state.activeIndex, mapReady);
  if (state.phase === "pending") return { state: { ...state, pickWhenReady: true }, effects: [] };
  if (hasOptions(state)) return choose(state, 0, mapReady);
  return unchanged(state);
}

function close(state: PlaceSearchState): Transition {
  if (!state.open && state.phase === "idle") return unchanged(state);
  return { state: closed(state), effects: state.phase === "pending" ? [{ type: "cancel" }] : [] };
}

function clear(state: PlaceSearchState): Transition {
  return {
    state: { ...closed(state), text: "", query: null, chosen: false },
    effects: [{ type: "cancel" }],
  };
}

function retry(state: PlaceSearchState): Transition {
  if (state.phase !== "failed" || state.query === null) return unchanged(state);
  return { state: { ...state, phase: "pending", open: true, retryAfterSeconds: null }, effects: [{ type: "runNow" }] };
}

export function placeTransition(state: PlaceSearchState, event: PlaceSearchEvent): Transition {
  switch (event.type) {
    case "edited":
      return edited(state, event.raw);
    case "responded":
      return responded(state, event);
    case "failed":
      return failed(state, event);
    case "arrowDown":
      return move(state, 1);
    case "arrowUp":
      return move(state, -1);
    case "enter":
      return enter(state, event.mapReady);
    case "choose":
      return choose(state, event.index, event.mapReady);
    case "close":
      return close(state);
    case "clear":
      return clear(state);
    case "retry":
      return retry(state);
  }
}

// Intro elige en la lista mientras haya una abierta o una petición pendiente; si no, lo recoge el formulario
export function placeEnterTarget(state: PlaceSearchState): "list" | "form" {
  return state.open ? "list" : "form";
}

// Qué dice el estado de la búsqueda; el texto en castellano lo pone la interfaz
export function placeStatus(state: PlaceSearchState): PlaceStatus | null {
  switch (state.phase) {
    case "idle":
      return null;
    case "pending":
      return { kind: "searching" };
    case "results":
      return { kind: "count", count: state.results.length };
    case "empty":
      return { kind: "empty" };
    case "throttled":
      return { kind: "throttled", seconds: state.retryAfterSeconds ?? 0 };
    case "failed":
      return { kind: "failed" };
    case "mapUnavailable":
      return { kind: "mapUnavailable" };
  }
}

// El texto del estado en castellano; con resultados solo lo oyen los lectores de pantalla
export function placeStatusText(status: PlaceStatus): string {
  switch (status.kind) {
    case "searching":
      return es.place.searching;
    case "count":
      return status.count === 1 ? es.place.countOne : es.place.countMany.replace("{count}", String(status.count));
    case "empty":
      return es.place.empty;
    case "throttled":
      return status.seconds === 1 ? es.place.throttledOne : es.place.throttledMany.replace("{seconds}", String(status.seconds));
    case "failed":
      return es.place.failed;
    case "mapUnavailable":
      return es.place.mapUnavailable;
  }
}
