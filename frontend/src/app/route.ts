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
  | "notFound";

// Cualquier segmento no vacío llega a la ficha, que dice «no disponible» si no es un id
const ASSET_PATH = /^\/map\/assets\/([^/]+)(\/?)$/;
const ASSET_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

const REDIRECTS: Partial<Record<Route, string>> = {
  redirectToMap: "/map",
  redirectToRegister: "/register",
  redirectToLogin: "/login",
  redirectToLegal: "/legal",
  redirectToPrivacy: "/privacy",
  redirectToProfile: "/profile",
};

export function resolveRoute(pathname: string): Route {
  const asset = ASSET_PATH.exec(pathname);
  if (asset) return asset[2] === "/" ? "redirectToAssetDetail" : "assetDetail";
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

// replaceState y no pushState al normalizar: Atrás no debe devolver a la dirección sin normalizar
export function redirectTarget(pathname: string): string | null {
  const route = resolveRoute(pathname);
  if (route === "redirectToAssetDetail") return pathname.slice(0, -1);
  return REDIRECTS[route] ?? null;
}

function isMapArea(pathname: string): boolean {
  const route = resolveRoute(pathname);
  return route === "map" || route === "assetDetail";
}

// El mapa y su ficha son la misma pantalla: abrir o cerrar la ficha no mueve el foco
export function movesFocusToZone(previous: string, next: string): boolean {
  return previous !== next && !(isMapArea(previous) && isMapArea(next));
}
