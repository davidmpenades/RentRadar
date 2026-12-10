import type { AssetDetail, AssetDetailOutcome } from "../api/assetDetail";
import type { FailureKind } from "../api/publicAssets";
import { es } from "../i18n/es";

export type DetailView =
  | { kind: "loading" }
  | { kind: "loaded"; detail: AssetDetail }
  | { kind: "notFound" }
  | { kind: "error"; failure: FailureKind | "unexpected" };

export const LOADING_VIEW: DetailView = { kind: "loading" };
export const NOT_FOUND_VIEW: DetailView = { kind: "notFound" };

export function detailView(outcome: AssetDetailOutcome): DetailView {
  switch (outcome.status) {
    case "loaded":
      return { kind: "loaded", detail: outcome.detail };
    case "notFound":
      return NOT_FOUND_VIEW;
    case "failed":
      return { kind: "error", failure: outcome.reason };
  }
}

// Lo que la región de estado anuncia; con la ficha cargada no anuncia nada
export function detailStatusText(view: DetailView): string {
  switch (view.kind) {
    case "loading":
      return es.detail.loading;
    case "notFound":
      return es.detail.unavailable;
    case "error":
      return es.detail.errors[view.failure];
    case "loaded":
      return "";
  }
}

// Al cerrar, el foco vuelve a la tarjeta que abrió la ficha si sigue en el panel; si no, a la cabecera del panel
export function closeFocusTarget(openerId: string | null, cardExists: boolean): "card" | "header" {
  return openerId !== null && cardExists ? "card" : "header";
}
