import type { Rect } from "./centering";

export const OPTION_HEIGHT_PX = 44;
export const MAX_VISIBLE_OPTIONS = 5;

const EDGE_MARGIN_PX = 8;
const ATTRIBUTION_GAP_PX = 4;
// Deja a la izquierda el círculo «Filtros»: 44 px más 4 de margen
const FILTERS_CIRCLE_CLEARANCE_PX = 48;
const NARROW_TOP_CLEARANCE_PX = 24;
const FIELD_GAP_PX = 4;

export type ListBoxInput = {
  layout: "narrow" | "wide";
  // Zona del mapa, atribución, zoom, campo y zona pulsable del círculo «Resultados», en píxeles de la ventana
  zone: Rect;
  attribution: Rect | null;
  zoom: Rect | null;
  field: Rect;
  resultsCircle: Rect | null;
  // Alto de la fila de estado y de la cita, medido aparte
  chromeHeight: number;
};

export type ListBox = {
  top: number;
  left: number;
  right: number;
  maxHeight: number;
  optionsMaxHeight: number;
};

// Dónde cabe la lista sin tapar la atribución, el zoom ni el círculo «Resultados»
export function listBox(input: ListBoxInput): ListBox {
  const { layout, zone, attribution, zoom, field, resultsCircle, chromeHeight } = input;
  const wide = layout === "wide";
  const top = wide
    ? field.bottom + FIELD_GAP_PX
    : Math.max(
        zone.top + NARROW_TOP_CLEARANCE_PX,
        attribution ? attribution.bottom + ATTRIBUTION_GAP_PX : 0,
      );
  const left = wide ? field.left : zone.left + FILTERS_CIRCLE_CLEARANCE_PX;
  const right = wide ? field.right : (zoom ? zoom.left : zone.right) - EDGE_MARGIN_PX;

  const overlapsCircle = resultsCircle !== null && left < resultsCircle.right && right > resultsCircle.left;
  const bottomLimit = overlapsCircle
    ? Math.min(zone.bottom - EDGE_MARGIN_PX, resultsCircle.top - EDGE_MARGIN_PX)
    : zone.bottom - EDGE_MARGIN_PX;

  const maxHeight = Math.max(0, bottomLimit - top);
  const optionsMaxHeight = Math.max(0, Math.min(MAX_VISIBLE_OPTIONS * OPTION_HEIGHT_PX, maxHeight - chromeHeight));
  return { top, left, right, maxHeight, optionsMaxHeight };
}

export type ListBelowFieldInput = {
  field: Rect;
  // Borde de abajo de la parte visible de la pantalla: con el teclado del móvil, el del visor
  viewportBottom: number;
  chromeHeight: number;
};

// Sin mapa: justo debajo del campo, con su ancho, y hasta 8 px del borde de abajo
export function listBelowField({ field, viewportBottom, chromeHeight }: ListBelowFieldInput): ListBox {
  const top = field.bottom + FIELD_GAP_PX;
  const maxHeight = Math.max(0, viewportBottom - EDGE_MARGIN_PX - top);
  const optionsMaxHeight = Math.max(0, Math.min(MAX_VISIBLE_OPTIONS * OPTION_HEIGHT_PX, maxHeight - chromeHeight));
  return { top, left: field.left, right: field.right, maxHeight, optionsMaxHeight };
}
