import type { AppNavigator } from "./navigation";
import type { Route } from "./route";

// Controles C0, DEL y C1: el navegador elimina tabuladores y saltos de línea al interpretar una dirección
function hasControlCharacter(value: string): boolean {
  for (let index = 0; index < value.length; index++) {
    const code = value.charCodeAt(index);
    if (code <= 0x1f || (code >= 0x7f && code <= 0x9f)) return true;
  }
  return false;
}

// Destino válido: ruta relativa que empieza por una sola barra, sin esquema, sin host y sin barra invertida
export function validReturnPath(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  if (!raw.startsWith("/") || raw.startsWith("//")) return null;
  if (raw.includes("\\") || hasControlCharacter(raw)) return null;
  return raw;
}

export function loginPathFor(path: string): string {
  const valid = validReturnPath(path);
  return valid === null ? "/login" : `/login?next=${encodeURIComponent(valid)}`;
}

const DEFAULT_DESTINATION = "/map";

const PROFILE_PATH = "/profile";

// La única defensa contra una redirección abierta: el next de la dirección se usa solo si es un destino válido.
// Un destino pedido (como volver a «Contactar») manda: la propuesta del alias espera a otra entrada
export function afterLoginDestination(search: string, propose: boolean): { path: string; proposal: boolean } {
  const requested = validReturnPath(new URLSearchParams(search).get("next"));
  if (requested !== null) return { path: requested, proposal: false };
  return propose ? { path: PROFILE_PATH, proposal: true } : { path: DEFAULT_DESTINATION, proposal: false };
}

// La dirección se lee al salir y no antes: no se guarda nada en el navegador. Devuelve si sigue la propuesta
export function leaveAfterLogin(navigator: Pick<AppNavigator, "getSearch" | "replace">, propose: boolean): boolean {
  const { path, proposal } = afterLoginDestination(navigator.getSearch(), propose);
  navigator.replace(path);
  return proposal;
}

// La propuesta solo vive en la página del perfil: cualquier otra la deja atrás
export function proposalSurvives(route: Route): boolean {
  return route === "profile" || route === "redirectToProfile";
}
