import { useEffect, useState, useSyncExternalStore } from "react";

import { classifySuggestionFailure, fetchMunicipalitySuggestions, type SuggestionList } from "../api/municipalities";
import { createRequestScheduler, type ScheduledRequest } from "../map/scheduler";
import {
  INITIAL_PLACE_STATE,
  placeTransition,
  type PlaceSearchEffect,
  type PlaceSearchEvent,
  type PlaceSearchState,
  type PlaceSuggestion,
} from "./placeSearch";

// Espera propia: que cambie la de los bienes del mapa no debe cambiar la de las sugerencias
const SUGGESTION_DELAY_MS = 300;

// Los eventos que dependen del mapa los completa el controlador con su estado de ese momento
export type PlaceUserEvent =
  | Exclude<PlaceSearchEvent, { type: "responded" | "failed" | "enter" | "choose" }>
  | { type: "enter" }
  | { type: "choose"; index: number };

type MapBridge = {
  isMapReady: () => boolean;
  onCenter: (suggestion: PlaceSuggestion) => void;
};

type ControllerOptions<Handle> = MapBridge & {
  initialState?: PlaceSearchState;
  fetchSuggestions: (query: string, signal: AbortSignal) => Promise<SuggestionList>;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  logError: (error: unknown) => void;
};

export function createPlaceSearch<Handle>(options: ControllerOptions<Handle>) {
  const { fetchSuggestions, logError } = options;
  let bridge: MapBridge = { isMapReady: options.isMapReady, onCenter: options.onCenter };
  let state = options.initialState ?? INITIAL_PLACE_STATE;
  const listeners = new Set<() => void>();

  const scheduler = createRequestScheduler({
    delayMs: SUGGESTION_DELAY_MS,
    setTimer: options.setTimer,
    clearTimer: options.clearTimer,
    run: request,
  });

  function request({ signal, isCurrent }: ScheduledRequest): void {
    const query = state.query;
    if (query === null) return;
    fetchSuggestions(query, signal).then(
      (list) => {
        if (!isCurrent()) return;
        apply({ type: "responded", query, results: list.results, attribution: list.attribution, mapReady: bridge.isMapReady() });
      },
      (error: unknown) => {
        if (!isCurrent() || signal.aborted) return;
        try {
          apply({ type: "failed", query, failure: classifySuggestionFailure(error) });
        } catch (unexpected) {
          // Un fallo del código no se esconde, pero la persona no se queda esperando
          logError(unexpected);
          apply({ type: "failed", query, failure: { kind: "failed" } });
        }
      },
    );
  }

  function run(effect: PlaceSearchEffect): void {
    if (effect.type === "schedule") scheduler.schedule();
    else if (effect.type === "runNow") scheduler.runNow();
    else if (effect.type === "cancel") scheduler.cancel();
    else bridge.onCenter(effect.suggestion);
  }

  function apply(event: PlaceSearchEvent): void {
    const next = placeTransition(state, event);
    const changed = next.state !== state;
    state = next.state;
    if (changed) listeners.forEach((listener) => listener());
    next.effects.forEach(run);
  }

  return {
    getState: (): PlaceSearchState => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    dispatch(event: PlaceUserEvent): void {
      if (event.type === "enter" || event.type === "choose") apply({ ...event, mapReady: bridge.isMapReady() });
      else apply(event);
    },
    // El mapa y su centrado cambian de un pintado a otro; el controlador usa siempre los últimos
    bind(next: MapBridge): void {
      bridge = next;
    },
    cancel: () => scheduler.cancel(),
  };
}

export function usePlaceSuggestions(mapBridge: MapBridge, initialState?: PlaceSearchState) {
  const [controller] = useState(() =>
    createPlaceSearch({
      ...mapBridge,
      initialState,
      fetchSuggestions: fetchMunicipalitySuggestions,
      setTimer: (callback, ms) => setTimeout(callback, ms),
      clearTimer: (handle) => clearTimeout(handle),
      logError: (error) => console.error(error),
    }),
  );

  const { isMapReady, onCenter } = mapBridge;
  useEffect(() => controller.bind({ isMapReady, onCenter }), [controller, isMapReady, onCenter]);

  // Al desmontar no queda ninguna espera ni petición en vuelo
  useEffect(() => () => controller.cancel(), [controller]);

  const state = useSyncExternalStore(controller.subscribe, controller.getState, controller.getState);
  return { state, dispatch: controller.dispatch };
}
