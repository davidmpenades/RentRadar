import { es } from "../i18n/es";

type Piece = "bar" | "panel";
type Layout = "narrow" | "wide";
type Direction = "up" | "down" | "left" | "right";

export type FoldButtonProps = {
  piece: Piece;
  folded: boolean;
  // Solo cambia el sentido del panel; la barra no la necesita
  layout?: Layout;
  filtersApplied: boolean;
  onToggle: () => void;
};

const NAMES: Record<Piece, string> = { bar: es.fold.filters, panel: es.fold.results };

// Hacia dónde se pliega la pieza si está desplegada y hacia dónde se despliega si está plegada
function directionOf(piece: Piece, folded: boolean, layout: Layout | undefined): Direction {
  if (piece === "bar") return folded ? "down" : "up";
  if (layout === "wide") return folded ? "right" : "left";
  return folded ? "up" : "down";
}

// Sin hooks: el id de la descripción sale de la pieza, que solo tiene un círculo
export function FoldButton({ piece, folded, layout, filtersApplied, onToggle }: FoldButtonProps) {
  const hasDot = piece === "bar" && folded && filtersApplied;
  const descriptionId = `fold-${piece}-description`;
  return (
    <button
      type="button"
      className="fold-button"
      aria-label={NAMES[piece]}
      aria-expanded={!folded}
      aria-describedby={hasDot ? descriptionId : undefined}
      data-piece={piece}
      data-direction={directionOf(piece, folded, layout)}
      onClick={onToggle}
    >
      <span className="fold-circle" aria-hidden="true">
        <svg
          className="fold-chevron"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2.5}
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
          focusable="false"
        >
          <path d="M6 15l6-6 6 6" />
        </svg>
        {hasDot && <span className="fold-dot" aria-hidden="true" />}
      </span>
      {hasDot && (
        <span id={descriptionId} className="sr-only">
          {es.fold.filtersApplied}
        </span>
      )}
    </button>
  );
}
