export type Route =
  | "home"
  | "redirectToMap"
  | "map"
  | "redirectToAssetDetail"
  | "assetDetail"
  | "redirectToRegister"
  | "register"
  | "redirectToLogin"
  | "login"
  | "redirectToLegal"
  | "legal"
  | "redirectToPrivacy"
  | "privacy"
  | "redirectToProfile"
  | "profile"
  | "redirectToMessages"
  | "messages"
  | "redirectToConversation"
  | "conversation"
  | "redirectToOwnAsset"
  | "ownAsset"
  | "redirectToNewAsset"
  | "newAsset"
  | "notFound";

// Cualquier segmento no vacío llega a la ficha, que dice «no disponible» si no es un id
const ASSET_PATH = /^\/map\/assets\/([^/]+)(\/?)$/;
const ASSET_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

// Igual que la ficha: cualquier segmento no vacío llega a la página, que dice «no encontrada» si no es un id
const CONVERSATION_PATH = /^\/messages\/([^/]+)(\/?)$/;

// Igual: cualquier segmento salvo «new», que es el alta, llega a la página, que dice «no encontramos este bien»
const OWN_ASSET_PATH = /^\/profile\/assets\/(?!new\/?$)([^/]+)(\/?)$/;

const REDIRECTS: Partial<Record<Route, string>> = {
  redirectToMap: "/map",
  redirectToRegister: "/register",
  redirectToNewAsset: "/profile/assets/new",
  redirectToLogin: "/login",
  redirectToLegal: "/legal",
  redirectToPrivacy: "/privacy",
  redirectToProfile: "/profile",
  redirectToMessages: "/messages",
};

export function resolveRoute(pathname: string): Route {
  const asset = ASSET_PATH.exec(pathname);
  if (asset) return asset[2] === "/" ? "redirectToAssetDetail" : "assetDetail";
  const conversation = CONVERSATION_PATH.exec(pathname);
  if (conversation) return conversation[2] === "/" ? "redirectToConversation" : "conversation";
  if (pathname === "/profile/assets/new") return "newAsset";
  if (pathname === "/profile/assets/new/") return "redirectToNewAsset";
  const ownAsset = OWN_ASSET_PATH.exec(pathname);
  if (ownAsset) return ownAsset[2] === "/" ? "redirectToOwnAsset" : "ownAsset";
  if (pathname === "/") return "home";
  if (pathname === "/map/") return "redirectToMap";
  if (pathname === "/map") return "map";
  if (pathname === "/register/") return "redirectToRegister";
  if (pathname === "/register") return "register";
  if (pathname === "/login/") return "redirectToLogin";
  if (pathname === "/login") return "login";
  if (pathname === "/legal/") return "redirectToLegal";
  if (pathname === "/legal") return "legal";
  if (pathname === "/privacy/") return "redirectToPrivacy";
  if (pathname === "/privacy") return "privacy";
  if (pathname === "/profile/") return "redirectToProfile";
  if (pathname === "/profile") return "profile";
  if (pathname === "/messages/") return "redirectToMessages";
  if (pathname === "/messages") return "messages";
  return "notFound";
}

export function assetIdOf(pathname: string): string | null {
  return ASSET_PATH.exec(pathname)?.[1] ?? null;
}

export function assetPath(id: string): string {
  return `/map/assets/${id}`;
}

// Solo el UUID v4 canónico se pide a la API; cualquier otro texto no existe
export function isAssetId(id: string): boolean {
  return ASSET_ID.test(id);
}

export function conversationIdOf(pathname: string): string | null {
  return CONVERSATION_PATH.exec(pathname)?.[1] ?? null;
}

export function conversationPath(id: string): string {
  return `/messages/${id}`;
}

export function ownAssetIdOf(pathname: string): string | null {
  return OWN_ASSET_PATH.exec(pathname)?.[1] ?? null;
}

export function ownAssetPath(id: string): string {
  return `/profile/assets/${id}`;
}

// Los identificadores públicos de las conversaciones son UUID v4 canónicos, como los de los bienes
export function isConversationId(id: string): boolean {
  return ASSET_ID.test(id);
}

// replaceState y no pushState al normalizar: Atrás no debe devolver a la dirección sin normalizar
export function redirectTarget(pathname: string): string | null {
  const route = resolveRoute(pathname);
  if (route === "redirectToAssetDetail" || route === "redirectToConversation" || route === "redirectToOwnAsset") {
    return pathname.slice(0, -1);
  }
  return REDIRECTS[route] ?? null;
}

function isMapArea(pathname: string): boolean {
  const route = resolveRoute(pathname);
  return route === "map" || route === "assetDetail";
}

function isMessagingArea(pathname: string): boolean {
  const route = resolveRoute(pathname);
  return route === "messages" || route === "conversation";
}

// El mapa y su ficha son la misma pantalla, y la bandeja y sus conversaciones también: ahí no se mueve el foco
export function movesFocusToZone(previous: string, next: string): boolean {
  if (previous === next) return false;
  return !(isMapArea(previous) && isMapArea(next)) && !(isMessagingArea(previous) && isMessagingArea(next));
}
