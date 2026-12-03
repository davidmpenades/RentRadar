import { hasActiveFilters, type FilterState } from "../search/filters";
import type { FoldState } from "./foldState";

export type BarView = {
  barMounted: boolean;
  buttonMounted: boolean;
  filtersApplied: boolean;
};

// Con el estilo fallido no hay mapa sobre el que plegar: ni barra ni círculo
export function barView(fold: FoldState, filters: FilterState, styleFailed: boolean): BarView {
  return {
    barMounted: !styleFailed && !fold.barFolded,
    buttonMounted: !styleFailed,
    filtersApplied: hasActiveFilters(filters),
  };
}
