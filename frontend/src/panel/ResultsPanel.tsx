import { useRef } from "react";

import { es } from "../i18n/es";
import type { ViewState } from "../state/viewState";
import { AssetCard } from "./AssetCard";
import { statusText } from "./header";

type ResultsPanelProps = {
  view: ViewState;
  folded: boolean;
  onRetry: () => void;
  onReset: () => void;
  onClearFilters: () => void;
  onClearSelection: () => void;
  onOpenAsset: (id: string) => void;
};

const BUTTON = "btn btn-primary mt-3";

// Plegado queda solo para lectores: la región de estado sigue anunciando y no se pinta nada
const FOLDED_CLASSES = "sr-only";
const OPEN_CLASSES =
  "glass absolute inset-x-0 bottom-0 z-10 flex h-(--panel-height) flex-col rounded-t-surface min-[900px]:inset-y-0 min-[900px]:right-auto min-[900px]:h-auto min-[900px]:w-[400px] min-[900px]:rounded-t-none min-[900px]:rounded-r-surface";

type PanelActionProps = Omit<ResultsPanelProps, "folded" | "onOpenAsset"> & { afterAction: () => void };

function PanelAction({ view, onRetry, onReset, onClearFilters, onClearSelection, afterAction }: PanelActionProps) {
  const run = (action: () => void) => () => {
    action();
    afterAction();
  };
  if (view.kind === "error") {
    return (
      <button type="button" onClick={run(onRetry)} className={BUTTON}>
        {es.map.retry}
      </button>
    );
  }
  if (view.kind === "selection") {
    return (
      <button type="button" onClick={run(onClearSelection)} className={BUTTON}>
        {es.panel.showAll}
      </button>
    );
  }
  const canClearFilters = view.kind === "empty" && view.filtered;
  const canResetView = (view.kind === "empty" || view.kind === "zoomIn") && view.canReset;
  return (
    <>
      {canClearFilters && (
        <button type="button" onClick={run(onClearFilters)} className={BUTTON}>
          {es.search.clearAll}
        </button>
      )}
      {canResetView && (
        <button type="button" onClick={run(onReset)} className={BUTTON}>
          {es.panel.resetView}
        </button>
      )}
    </>
  );
}

export function ResultsPanel({
  view,
  folded,
  onRetry,
  onReset,
  onClearFilters,
  onClearSelection,
  onOpenAsset,
}: ResultsPanelProps) {
  const status = statusText(view);
  const headerRef = useRef<HTMLDivElement>(null);
  // El botón pulsado desaparece al cambiar el estado: el foco pasa antes a la cabecera, que no se anuncia por enfocarla
  const focusHeader = () => headerRef.current?.focus();
  // Con el estilo fallido el mensaje y «Reintentar» ocupan el mapa: el panel no se pinta
  if (view.kind === "styleError") return null;
  return (
    <aside
      aria-label={es.panel.label}
      data-results-panel=""
      data-folded={folded ? "" : undefined}
      className={folded ? FOLDED_CLASSES : OPEN_CLASSES}
    >
      <div className="shrink-0 px-4 py-3">
        <div ref={headerRef} data-panel-header="" tabIndex={-1}>
          {/* Siempre presente: un anuncio solo se produce si cambia su texto */}
          <div role="status" aria-live="polite">
            {status && <h2 className="text-lg leading-snug font-semibold">{status}</h2>}
          </div>
          {!folded && (
            <PanelAction
              view={view}
              onRetry={onRetry}
              onReset={onReset}
              onClearFilters={onClearFilters}
              onClearSelection={onClearSelection}
              afterAction={focusHeader}
            />
          )}
        </div>
      </div>
      {!folded && (view.kind === "results" || view.kind === "selection") && (
        <ul className="min-h-0 flex-1 overflow-y-auto overscroll-contain border-t border-ink/10 px-4">
          {view.cards.map((asset) => (
            <AssetCard key={asset.public_id} asset={asset} onOpen={onOpenAsset} />
          ))}
        </ul>
      )}
    </aside>
  );
}
