import { useCallback, useEffect, useLayoutEffect, useMemo, useReducer, useRef, useState } from "react";

import { fetchPublicAssets } from "../api/publicAssets";
import { es } from "../i18n/es";
import { circlesToFeatureCollection } from "../map/circles";
import { loadAssetsForView } from "../map/loadAssets";
import { MapView } from "../map/MapView";
import type { VisibleBounds } from "../map/requestBox";
import { createRequestScheduler, REQUEST_DELAY_MS } from "../map/scheduler";
import { atInitialView, type Viewport } from "../map/viewport";
import { ResultsPanel } from "../panel/ResultsPanel";
import { FilterBar } from "../search/FilterBar";
import { PlaceField } from "../search/PlaceField";
import {
  appliedFilters,
  clearFilters,
  filtersQuery,
  NO_FILTERS,
  setText,
  toggleCategory,
  type AppliedFilters,
  type FilterState,
} from "../search/filters";
import { usePlaceSuggestions } from "../search/usePlaceSuggestions";
import {
  coversMapControls,
  foldReducer,
  measuresFrom,
  shouldFocusPanelButton,
  shouldResetFolds,
  type FoldState,
} from "../state/foldState";
import { barView } from "../state/foldView";
import { INITIAL_REQUEST, requestCircles, startLoading, viewState, type RequestState } from "../state/viewState";
import { FoldButton } from "../ui/FoldButton";
import { useWideLayout } from "../ui/useWideLayout";

const INITIAL_FOLD: FoldState = { barFolded: false, panelFolded: false, covered: false };

// Las lecturas con las que arrancan los círculos y con las que se reinician tras un fallo del estilo
function readCovers(zone: HTMLElement): boolean {
  return coversMapControls(
    measuresFrom({
      innerWidth: window.innerWidth,
      innerHeight: window.innerHeight,
      rootFontSize: getComputedStyle(document.documentElement).fontSize,
      zoneHeight: zone.clientHeight,
    }),
  );
}

export function MapPage() {
  const [request, setRequest] = useState<RequestState>(INITIAL_REQUEST);
  const [styleFailed, setStyleFailed] = useState(false);
  // Si el foco estaba en un círculo cuando falló el estilo: «Reintentar» lo recibe al montarse
  const [focusRetry, setFocusRetry] = useState(false);
  const styleWasFailed = useRef(false);
  const [atInitial, setAtInitial] = useState(true);
  const [resetSignal, setResetSignal] = useState(0);
  const [filters, setFilters] = useState<FilterState>(clearFilters);
  const [fold, dispatchFold] = useReducer(foldReducer, INITIAL_FOLD);
  // Los filtros de la petición lanzada: el panel los usa para decir «con estos filtros» solo de lo pedido con ellos
  const [requestedFilters, setRequestedFilters] = useState<AppliedFilters>(NO_FILTERS);
  const boundsRef = useRef<VisibleBounds | null>(null);
  // Lo que lee run: el estado llega tarde a una petición lanzada en el mismo evento
  const filtersRef = useRef<AppliedFilters>(NO_FILTERS);
  const schedulerRef = useRef<ReturnType<typeof createRequestScheduler<number>> | null>(null);
  const zoneRef = useRef<HTMLDivElement>(null);
  // Verdadero desde que el mapa terminó de cargar, con su estilo; falso mientras el estilo falla
  const mapReadyRef = useRef(false);
  // Lo que lee el observador del tamaño de la zona: el estado de plegado de la última pintura
  const foldRef = useRef(fold);

  const view = viewState({
    styleFailed,
    request,
    atInitialView: atInitial,
    filtersActive: filtersQuery(requestedFilters) !== "",
  });
  const bar = barView(fold, filters, styleFailed);
  const layout = useWideLayout();
  const isMapReady = useCallback(() => mapReadyRef.current, []);
  // Hasta que el mapa se mueva al elegir, elegir un municipio no hace nada más que rellenar el campo
  const handleCenter = useCallback(() => {}, []);
  const { state: placeState, dispatch: placeDispatch } = usePlaceSuggestions({ isMapReady, onCenter: handleCenter });
  useLayoutEffect(() => {
    foldRef.current = fold;
  });

  // Antes de pintar, para que a 667 × 375 el panel no se vea desplegado ni un instante; después, con cada cambio de tamaño de la zona (ventana o barra)
  useLayoutEffect(() => {
    const zone = zoneRef.current;
    if (!zone) return;
    dispatchFold({ type: "start", covers: readCovers(zone) });
    const observer = new ResizeObserver(() => {
      const nowCovers = readCovers(zone);
      const panel = zone.querySelector("[data-results-panel]");
      // El foco pasa al círculo antes de que el panel se pliegue, o caería en body
      if (shouldFocusPanelButton(foldRef.current, nowCovers, panel?.contains(document.activeElement) ?? false)) {
        zone.querySelector<HTMLElement>('.fold-button[data-piece="panel"]')?.focus();
      }
      dispatchFold({ type: "zoneResized", covers: nowCovers });
    });
    observer.observe(zone);
    return () => observer.disconnect();
  }, []);

  // Tras el commit del reintento la barra ya está montada: la zona se lee con ella, no con la altura que tenía durante el fallo
  useLayoutEffect(() => {
    const zone = zoneRef.current;
    if (zone && shouldResetFolds(styleWasFailed.current, styleFailed)) {
      dispatchFold({ type: "reset", covers: readCovers(zone) });
    }
    styleWasFailed.current = styleFailed;
  }, [styleFailed]);

  const circles = useMemo(() => circlesToFeatureCollection(requestCircles(request)), [request]);

  useEffect(() => {
    const scheduler = createRequestScheduler({
      delayMs: REQUEST_DELAY_MS,
      setTimer: (callback, ms) => window.setTimeout(callback, ms),
      clearTimer: (handle) => window.clearTimeout(handle),
      run: (scheduled) => {
        const bounds = boundsRef.current;
        if (!bounds) return;
        // Si el cuadro no se pide, el aviso llega en el mismo lote y «Buscando» no llega a pintarse
        setRequest(startLoading);
        setRequestedFilters(filtersRef.current);
        void loadAssetsForView({
          bounds,
          request: scheduled,
          filters: filtersRef.current,
          fetchAssets: fetchPublicAssets,
          report: setRequest,
          logError: (error) => console.error(error),
        });
      },
    });
    schedulerRef.current = scheduler;
    return () => {
      scheduler.cancel();
      schedulerRef.current = null;
    };
  }, []);

  const handleReady = useCallback((viewport: Viewport) => {
    mapReadyRef.current = true;
    boundsRef.current = viewport.bounds;
    setAtInitial(atInitialView(viewport));
    schedulerRef.current?.runNow();
  }, []);

  const handleMoveStart = useCallback(() => {
    schedulerRef.current?.cancel();
  }, []);

  const handleMoveEnd = useCallback((viewport: Viewport) => {
    boundsRef.current = viewport.bounds;
    setAtInitial(atInitialView(viewport));
    schedulerRef.current?.schedule();
  }, []);

  const handleStyleFailed = useCallback(() => {
    // Los círculos siguen montados hasta que se pinte el fallo: es la última vez que se sabe dónde estaba el foco
    setFocusRetry(document.activeElement?.closest(".fold-button") != null);
    mapReadyRef.current = false;
    // La barra se desmonta con el fallo: la lista no puede quedar abierta ni con una petición viva
    placeDispatch({ type: "close" });
    setStyleFailed(true);
  }, [placeDispatch]);

  const handleStyleRetry = useCallback(() => {
    mapReadyRef.current = false;
    setStyleFailed(false);
    setRequest(INITIAL_REQUEST);
  }, []);

  // El foco pasa al círculo antes de que la barra se desmonte, o caería en body; el texto se conserva
  const handleToggleBar = () => {
    if (!fold.barFolded) {
      placeDispatch({ type: "close" });
      zoneRef.current?.querySelector<HTMLElement>('.fold-button[data-piece="bar"]')?.focus();
    }
    dispatchFold({ type: "toggleBar" });
  };

  const handleRetry = useCallback(() => schedulerRef.current?.runNow(), []);

  const handleReset = useCallback(() => setResetSignal((current) => current + 1), []);

  // El estado siguiente se calcula aquí y no dentro de un actualizador: StrictMode lo ejecuta dos veces
  const changeFilters = (next: FilterState, timing: "now" | "delayed") => {
    const applied = appliedFilters(next);
    // Un espacio final no cambia lo que se pide: no hay petición nueva
    const changed = filtersQuery(applied) !== filtersQuery(filtersRef.current);
    setFilters(next);
    filtersRef.current = applied;
    if (!changed) return;
    if (timing === "now") schedulerRef.current?.runNow();
    else schedulerRef.current?.schedule();
  };

  return (
    <main className="flex h-full flex-col overflow-hidden">
      <h1 className="sr-only">{es.map.heading}</h1>
      {bar.barMounted && (
        <FilterBar
          filters={filters}
          onToggleCategory={(slug) => changeFilters(toggleCategory(filters, slug), "now")}
          onTextChange={(raw) => changeFilters(setText(filters, raw), "delayed")}
          onSubmit={() => schedulerRef.current?.runNow()}
          onClearText={() => changeFilters(setText(filters, ""), "now")}
          onClearAll={() => changeFilters(clearFilters(), "now")}
        >
          <PlaceField state={placeState} layout={layout} dispatch={placeDispatch} />
        </FilterBar>
      )}
      <div ref={zoneRef} data-map-zone className="relative min-h-0 flex-1">
        {bar.buttonMounted && (
          <FoldButton
            piece="bar"
            folded={fold.barFolded}
            filtersApplied={bar.filtersApplied}
            onToggle={handleToggleBar}
          />
        )}
        <MapView
          circles={circles}
          styleFailed={styleFailed}
          focusRetry={focusRetry}
          resetSignal={resetSignal}
          onStyleFailed={handleStyleFailed}
          onStyleRetry={handleStyleRetry}
          onReady={handleReady}
          onMoveStart={handleMoveStart}
          onMoveEnd={handleMoveEnd}
        />
        {!styleFailed && (
          <FoldButton
            piece="panel"
            folded={fold.panelFolded}
            layout={layout}
            filtersApplied={false}
            onToggle={() => dispatchFold({ type: "togglePanel" })}
          />
        )}
        <ResultsPanel
          view={view}
          folded={fold.panelFolded}
          onRetry={handleRetry}
          onReset={handleReset}
          onClearFilters={() => changeFilters(clearFilters(), "now")}
        />
      </div>
    </main>
  );
}
