import { filtersQuery, type AppliedFilters } from "../search/filters";
import type { RequestState } from "../state/viewState";
import { boxToQuery, requestBox, type VisibleBounds } from "./requestBox";

// Identifica lo que se pediría al servidor; null si la zona no se puede pedir
export function assetsRequestKey(bounds: VisibleBounds, filters: AppliedFilters): string | null {
  const box = requestBox(bounds);
  if (box.kind !== "ok") return null;
  const filtering = filtersQuery(filters);
  return filtering === "" ? boxToQuery(box.box) : `${boxToQuery(box.box)}&${filtering}`;
}

// Si tras centrar el cuadro pedido es el mismo, la respuesta cargada sirve y no hace falta otra petición
export function canReuseLoaded(request: RequestState, lastKey: string | null, nextKey: string | null): boolean {
  return request.kind === "loaded" && nextKey !== null && nextKey === lastKey;
}
