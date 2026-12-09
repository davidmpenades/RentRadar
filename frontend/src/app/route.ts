export type Route =
  | "home"
  | "redirectToMap"
  | "map"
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

export function resolveRoute(pathname: string): Route {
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
