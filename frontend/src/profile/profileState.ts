import type { OwnAsset, OwnAssetsOutcome } from "../api/ownAssets";
import type { FailureKind } from "../api/publicAssets";
import { es } from "../i18n/es";
import type { SessionStatus } from "../session/sessionState";

export type ProfileAccess = "wait" | "leave" | "show";

// Con la sesión por comprobar ni se sale ni se pide nada: una carga directa no debe rebotar
export function profileAccess(status: SessionStatus): ProfileAccess {
  if (status === "unknown") return "wait";
  return status === "authenticated" ? "show" : "leave";
}

export type OwnAssetsView =
  | { kind: "loading" }
  | { kind: "empty" }
  | { kind: "results"; assets: OwnAsset[]; incomplete: boolean }
  | { kind: "error"; failure: FailureKind | "unexpected" };

// La sesión caducada no es un estado de la lista: la página la resuelve fuera
export function ownAssetsView(outcome: OwnAssetsOutcome): OwnAssetsView | { kind: "expired" } {
  if (outcome.kind === "expired") return outcome;
  if (outcome.kind === "failed") return { kind: "error", failure: outcome.reason };
  const { results, incomplete } = outcome.list;
  return results.length === 0 ? { kind: "empty" } : { kind: "results", assets: results, incomplete };
}

// Lo que la región de estado anuncia en cada momento
export function ownAssetsStatusText(view: OwnAssetsView): string {
  switch (view.kind) {
    case "loading":
      return es.profile.loading;
    case "empty":
      return es.profile.empty;
    case "error":
      return es.profile.errors[view.failure];
    case "results": {
      const count = view.assets.length;
      if (view.incomplete) return es.profile.incomplete.replace("{count}", String(count));
      return count === 1 ? es.profile.countOne : es.profile.countMany.replace("{count}", String(count));
    }
  }
}

// Una caducidad no cierra una página con trabajo a medias; salir de la cuenta sí, para no dejarla a la vista
export function keptPageAccess(status: SessionStatus, { hasContent, signedOut }: { hasContent: boolean; signedOut: boolean }): ProfileAccess {
  const access = profileAccess(status);
  return access === "leave" && hasContent && !signedOut ? "show" : access;
}
