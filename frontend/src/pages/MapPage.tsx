import { useCallback, useEffect, useLayoutEffect, useMemo, useReducer, useRef, useState } from "react";

import { fetchPublicAssets } from "../api/publicAssets";
import { assetPath } from "../app/route";
import type { SearchHandoff } from "../app/searchHandoff";
import { AssetDetail } from "../detail/AssetDetail";
import { closeFocusTarget } from "../detail/detailState";
import { es } from "../i18n/es";
import { circlesToFeatureCollection } from "../map/circles";
import type { GeoPoint } from "../map/geodesy";
import { assetsAtPoint } from "../map/hitTest";
import { loadAssetsForView } from "../map/loadAssets";
import { centering, freeZoneFrom } from "../map/centering";
import { MapView, type CenterRequest } from "../map/MapView";
import { assetsRequestKey, canReuseLoaded } from "../map/requestReuse";
import type { VisibleBounds } from "../map/requestBox";
import { createRequestScheduler, REQUEST_DELAY_MS } from "../map/scheduler";
import { atInitialView, type Viewport } from "../map/viewport";
import { ResultsPanel } from "../panel/ResultsPanel";
import { arrivalFilters, arrivalPlaceState, parseArrival } from "../search/arrival";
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
import type { PlaceSuggestion } from "../search/placeSearch";
import { usePlaceSuggestions, type PlaceUserEvent } from "../search/usePlaceSuggestions";
import {
  coversMapControls,
  foldReducer,
  measuresFrom,
  shouldFocusPanelButton,
  shouldResetFolds,
  type FoldState,
} from "../state/foldState";
import { arrivalOnPlaceEvent, arrivalOnReady } from "../state/arrivalStart";
import { barView } from "../state/foldView";
import {
  INITIAL_REQUEST,
  loadedAssets,
  pruneSelection,
  requestCircles,
  startLoading,
  viewState,
  type RequestState,
} from "../state/viewState";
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

type MapPageProps = {
  handoff: SearchHandoff;
  // El bien abierto en la ficha, o null; la dirección es la que manda
  detailId: string | null;
  onOpenAsset: (id: string) => void;
  onCloseAsset: () => void;
  onNavigate: (path: string, state?: unknown) => void;
};

export function MapPage({ handoff, detailId, onOpenAsset, onCloseAsset, onNavigate }: MapPageProps) {
  // Se lee sin borrar (React puede ejecutar el inicializador dos veces) y se consume al montarse
  const [arrival] = useState(() => {
    const pending = handoff.peek();
    return { id: pending?.id ?? null, ...parseArrival(pending?.search) };
  });
  const arrivalId = arrival.id;
  useEffect(() => {
    if (arrivalId !== null) handoff.consume(arrivalId);
  }, [handoff, arrivalId]);
  const [request, setRequest] = useState<RequestState>(INITIAL_REQUEST);
  // Los bienes del punto pulsado en el mapa; el panel enseña solo esos hasta «Ver todos»
  const [selection, setSelection] = useState<readonly string[] | null>(null);
  const [styleFailed, setStyleFailed] = useState(false);
  // Si el foco estaba en un círculo cuando falló el estilo: «Reintentar» lo recibe al montarse
  const [focusRetry, setFocusRetry] = useState(false);
  const styleWasFailed = useRef(false);
  const [atInitial, setAtInitial] = useState(true);
  const [resetSignal, setResetSignal] = useState(0);
  const [filters, setFilters] = useState<FilterState>(() => arrivalFilters(arrival));
  const [fold, dispatchFold] = useReducer(foldReducer, INITIAL_FOLD);
  // Los filtros de la petición lanzada: el panel los usa para decir «con estos filtros» solo de lo pedido con ellos
  const [requestedFilters, setRequestedFilters] = useState<AppliedFilters>(NO_FILTERS);
  const boundsRef = useRef<VisibleBounds | null>(null);
  // Lo que lee run: el estado llega tarde a una petición lanzada en el mismo evento
  const filtersRef = useRef<AppliedFilters>(appliedFilters(arrivalFilters(arrival)));
  const schedulerRef = useRef<ReturnType<typeof createRequestScheduler<number>> | null>(null);
  const zoneRef = useRef<HTMLDivElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  // La tarjeta que abrió la ficha, para devolverle el foco al cerrar
  const openerRef = useRef<string | null>(null);
  const detailWasOpen = useRef(false);
  const detailOpen = detailId !== null;
  // Verdadero desde que el mapa terminó de cargar, con su estilo; falso mientras el estilo falla
  const mapReadyRef = useRef(false);
  // Lo que lee el observador del tamaño de la zona: el estado de plegado de la última pintura
  const foldRef = useRef(fold);
  const [centerRequest, setCenterRequest] = useState<CenterRequest | null>(null);
  const centerCountRef = useRef(0);
  // Lo que lee el fin de un movimiento para saber si la respuesta cargada sirve tras centrar
  const requestRef = useRef(request);
  const lastKeyRef = useRef<string | null>(null);
  const centeringRef = useRef(false);
  // El lugar de la llegada espera a que el mapa cargue; editar o borrar el campo lo descarta
  const pendingPlaceRef = useRef<PlaceSuggestion | null>(arrival.place);
  const centerOnRef = useRef<(suggestion: PlaceSuggestion, instant: boolean) => void>(() => {});

  const view = viewState({
    styleFailed,
    request,
    atInitialView: atInitial,
    filtersActive: filtersQuery(requestedFilters) !== "",
    selection,
  });
  const bar = barView(fold, filters, styleFailed);
  const layout = useWideLayout();
  const isMapReady = useCallback(() => mapReadyRef.current, []);
  // La zona libre se mide al elegir: depende de qué hay desplegado y de dónde están el zoom y la atribución en ese momento
  const centerOn = useCallback(
    (suggestion: PlaceSuggestion, instant: boolean) => {
      const zone = zoneRef.current;
      if (!zone) return;
      const rectOf = (selector: string) => zone.querySelector(selector)?.getBoundingClientRect() ?? null;
      const map = zone.getBoundingClientRect();
      const free = freeZoneFrom({
        map,
        layout,
        attribution: rectOf(".maplibregl-ctrl-attrib"),
        zoom: rectOf(".maplibregl-ctrl-top-right .maplibregl-ctrl-group"),
        panel: foldRef.current.panelFolded ? null : rectOf("[data-results-panel]"),
      });
      const target = centering(suggestion, free, { width: map.width, height: map.height });
      centeringRef.current = true;
      centerCountRef.current += 1;
      setCenterRequest({ id: centerCountRef.current, ...target, instant });
    },
    [layout],
  );
  const handleCenter = useCallback((suggestion: PlaceSuggestion) => centerOn(suggestion, false), [centerOn]);
  const { state: placeState, dispatch: placeDispatch } = usePlaceSuggestions(
    { isMapReady, onCenter: handleCenter },
    arrivalPlaceState(arrival),
  );
  const dispatchPlace = useCallback(
    (event: PlaceUserEvent) => {
      pendingPlaceRef.current = arrivalOnPlaceEvent(pendingPlaceRef.current, event);
      placeDispatch(event);
    },
    [placeDispatch],
  );
  useLayoutEffect(() => {
    foldRef.current = fold;
    requestRef.current = request;
    centerOnRef.current = centerOn;
  });

  // Al cerrar la ficha, el foco vuelve a la tarjeta que la abrió o a la cabecera del panel
  useEffect(() => {
    if (detailWasOpen.current && !detailOpen) {
      const zone = zoneRef.current;
      const opener = openerRef.current;
      const card =
        opener === null
          ? null
          : zone?.querySelector<HTMLElement>(`[data-results-panel] a[href="${assetPath(opener)}"]`);
      const header = zone?.querySelector<HTMLElement>("[data-panel-header]");
      const target = closeFocusTarget(opener, card != null) === "card" ? card : header;
      // Con el estilo fallido no hay panel: el foco queda en la página, no en body
      (target ?? mainRef.current)?.focus();
      openerRef.current = null;
    }
    detailWasOpen.current = detailOpen;
  }, [detailOpen]);

  const handleOpenAsset = useCallback(
    (id: string) => {
      openerRef.current = id;
      onOpenAsset(id);
    },
    [onOpenAsset],
  );

  // Desde el mapa no hay tarjeta a la que devolver el foco al cerrar: va a la cabecera del panel
  const handleMapClick = useCallback(
    (point: GeoPoint) => {
      const ids = assetsAtPoint(point, loadedAssets(requestRef.current));
      if (ids.length === 0) return;
      if (ids.length === 1) {
        openerRef.current = null;
        onOpenAsset(ids[0]!);
        return;
      }
      setSelection(ids);
      dispatchFold({ type: "openPanel" });
    },
    [onOpenAsset],
  );

  const report = useCallback((outcome: RequestState) => {
    setRequest(outcome);
    setSelection((current) => pruneSelection(current, outcome));
  }, []);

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
        lastKeyRef.current = assetsRequestKey(bounds, filtersRef.current);
        // Si el cuadro no se pide, el aviso llega en el mismo lote y «Buscando» no llega a pintarse
        setRequest(startLoading);
        setRequestedFilters(filtersRef.current);
        void loadAssetsForView({
          bounds,
          request: scheduled,
          filters: filtersRef.current,
          fetchAssets: fetchPublicAssets,
          report,
          logError: (error) => console.error(error),
        });
      },
    });
    schedulerRef.current = scheduler;
    return () => {
      scheduler.cancel();
      schedulerRef.current = null;
    };
  }, [report]);

  const handleReady = useCallback((viewport: Viewport) => {
    mapReadyRef.current = true;
    boundsRef.current = viewport.bounds;
    setAtInitial(atInitialView(viewport));
    const start = arrivalOnReady(pendingPlaceRef.current);
    pendingPlaceRef.current = start.pending;
    if (start.action.kind === "center") centerOnRef.current(start.action.place, true);
    else schedulerRef.current?.runNow();
  }, []);

  const handleMoveStart = useCallback(() => {
    schedulerRef.current?.cancel();
  }, []);

  const handleMoveEnd = useCallback((viewport: Viewport) => {
    boundsRef.current = viewport.bounds;
    setAtInitial(atInitialView(viewport));
    const justCentered = centeringRef.current;
    centeringRef.current = false;
    // Tras centrar en un sitio ya cargado el cuadro pedido es el mismo: se reutiliza la respuesta con la zona visible nueva
    if (justCentered) {
      const nextKey = assetsRequestKey(viewport.bounds, filtersRef.current);
      if (canReuseLoaded(requestRef.current, lastKeyRef.current, nextKey)) {
        setRequest((current) => (current.kind === "loaded" ? { ...current, visibleBounds: viewport.bounds } : current));
        return;
      }
    }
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
    setSelection(null);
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
    <>
      {/* inert: con la ficha encima, nada de debajo recibe foco, pulsación ni lectura */}
      <main
        ref={mainRef}
        tabIndex={-1}
        inert={detailOpen}
        className="flex h-full flex-col overflow-hidden outline-none!"
      >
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
            <PlaceField state={placeState} layout={layout} dispatch={dispatchPlace} />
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
            centerRequest={centerRequest}
            onStyleFailed={handleStyleFailed}
            onStyleRetry={handleStyleRetry}
            onReady={handleReady}
            onMoveStart={handleMoveStart}
            onMoveEnd={handleMoveEnd}
            onMapClick={handleMapClick}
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
            onClearSelection={() => setSelection(null)}
            onOpenAsset={handleOpenAsset}
          />
        </div>
      </main>
      {detailId !== null && (
        <AssetDetail key={detailId} assetId={detailId} onClose={onCloseAsset} onNavigate={onNavigate} />
      )}
    </>
  );
}
