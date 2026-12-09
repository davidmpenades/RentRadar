import { describe, expect, it } from "vitest";

import { resolveRoute } from "./route";

describe("resolveRoute", () => {
  it("muestra la página de inicio en la raíz, sin redirigir", () => {
    expect(resolveRoute("/")).toBe("home");
  });

  it("normaliza la dirección del mapa con barra final", () => {
    expect(resolveRoute("/map/")).toBe("redirectToMap");
  });

  it("muestra el mapa en /map", () => {
    expect(resolveRoute("/map")).toBe("map");
  });

  it("normaliza la dirección del registro con barra final", () => {
    expect(resolveRoute("/register/")).toBe("redirectToRegister");
  });

  it("muestra el registro en /register", () => {
    expect(resolveRoute("/register")).toBe("register");
  });

  it("normaliza la dirección de la entrada con barra final", () => {
    expect(resolveRoute("/login/")).toBe("redirectToLogin");
  });

  it("muestra la entrada en /login", () => {
    expect(resolveRoute("/login")).toBe("login");
  });

  it("muestra el aviso legal en /legal y normaliza la barra final", () => {
    expect(resolveRoute("/legal")).toBe("legal");
    expect(resolveRoute("/legal/")).toBe("redirectToLegal");
  });

  it("muestra la privacidad en /privacy y normaliza la barra final", () => {
    expect(resolveRoute("/privacy")).toBe("privacy");
    expect(resolveRoute("/privacy/")).toBe("redirectToPrivacy");
  });

  it("muestra el perfil en /profile y normaliza la barra final", () => {
    expect(resolveRoute("/profile")).toBe("profile");
    expect(resolveRoute("/profile/")).toBe("redirectToProfile");
  });

  it.each(["/PROFILE", "/profile/x", "/profile//", "/profiles", "/profile.html", "//profile"])(
    "muestra la página no encontrada en %j",
    (pathname) => {
      expect(resolveRoute(pathname)).toBe("notFound");
    },
  );

  it.each([
    "/otra",
    "/map//",
    "/map/x",
    "/maps",
    "/MAP",
    "/map.html",
    "/index.html",
    "/home",
    "/LEGAL",
    "/PRIVACY",
    "/legal//",
    "/privacy//",
    "//map",
    "",
    "/register//",
    "/REGISTER",
    "/register/x",
    "/registers",
    "//register",
    "/register.html",
    "/login//",
    "/LOGIN",
    "/login/x",
    "/logins",
    "//login",
    "/login.html",
  ])(
    "muestra la página no encontrada en %j",
    (pathname) => {
      expect(resolveRoute(pathname)).toBe("notFound");
    },
  );
});
