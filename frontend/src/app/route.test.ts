import { describe, expect, it } from "vitest";

import {
  assetIdOf,
  assetPath,
  conversationIdOf,
  conversationPath,
  isAssetId,
  isConversationId,
  movesFocusToZone,
  ownAssetIdOf,
  ownAssetPath,
  redirectTarget,
  resolveRoute,
} from "./route";

const ID = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";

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

describe("la ficha de un bien", () => {
  it("se muestra en /map/assets/<uuid> y normaliza la barra final", () => {
    expect(resolveRoute(`/map/assets/${ID}`)).toBe("assetDetail");
    expect(resolveRoute(`/map/assets/${ID}/`)).toBe("redirectToAssetDetail");
  });

  it.each(["no-es-un-uuid", ID.toUpperCase(), "123", "%E0%A4%A", "a".repeat(500)])(
    "cualquier segmento no vacío (%j) resuelve a la ficha, que dirá «no disponible»",
    (segment) => {
      expect(resolveRoute(`/map/assets/${segment}`)).toBe("assetDetail");
      expect(resolveRoute(`/map/assets/${segment}/`)).toBe("redirectToAssetDetail");
    },
  );

  it.each([
    "/map/assets",
    "/map/assets/",
    "/map/assets//",
    `/map/assets/${ID}//`,
    `/map/assets/${ID}/x`,
    "/map/assets/a/b",
    `//map/assets/${ID}`,
    `/MAP/assets/${ID}`,
    `/map/Assets/${ID}`,
    `/map/asset/${ID}`,
    `/map/${ID}`,
    "/map/x",
    `/assets/${ID}`,
  ])("muestra la página no encontrada en %j", (pathname) => {
    expect(resolveRoute(pathname)).toBe("notFound");
  });

  it("no cambia las rutas que ya existían", () => {
    expect(resolveRoute("/map")).toBe("map");
    expect(resolveRoute("/map/")).toBe("redirectToMap");
  });
});

describe("la mensajería", () => {
  it("muestra la bandeja en /messages y normaliza la barra final", () => {
    expect(resolveRoute("/messages")).toBe("messages");
    expect(resolveRoute("/messages/")).toBe("redirectToMessages");
  });

  it("muestra la conversación en /messages/<id> y normaliza la barra final", () => {
    expect(resolveRoute(`/messages/${ID}`)).toBe("conversation");
    expect(resolveRoute(`/messages/${ID}/`)).toBe("redirectToConversation");
  });

  it.each(["no-es-un-uuid", ID.toUpperCase(), "123", "%E0%A4%A", "a".repeat(500)])(
    "cualquier segmento no vacío (%j) resuelve a la conversación, que dirá «no encontrada» sin pedir nada",
    (segment) => {
      expect(resolveRoute(`/messages/${segment}`)).toBe("conversation");
      expect(resolveRoute(`/messages/${segment}/`)).toBe("redirectToConversation");
    },
  );

  it.each([
    "/MESSAGES",
    "/messages//",
    "//messages",
    "/message",
    "/messagess",
    "/messages.html",
    `/messages/${ID}//`,
    `/messages/${ID}/x`,
    "/messages/a/b",
    `/Messages/${ID}`,
    `/message/${ID}`,
    `/map/messages/${ID}`,
  ])("muestra la página no encontrada en %j", (pathname) => {
    expect(resolveRoute(pathname)).toBe("notFound");
  });
});

describe("la página del bien propio", () => {
  it("se muestra en /profile/assets/<uuid> y normaliza la barra final", () => {
    expect(resolveRoute(`/profile/assets/${ID}`)).toBe("ownAsset");
    expect(resolveRoute(`/profile/assets/${ID}/`)).toBe("redirectToOwnAsset");
  });

  it.each(["no-es-un-uuid", ID.toUpperCase(), "123", "%E0%A4%A", "a".repeat(500), "NEW"])(
    "cualquier segmento no vacío (%j) resuelve a la página, que dirá «no encontramos este bien» sin pedir nada",
    (segment) => {
      expect(resolveRoute(`/profile/assets/${segment}`)).toBe("ownAsset");
      expect(resolveRoute(`/profile/assets/${segment}/`)).toBe("redirectToOwnAsset");
    },
  );

  it.each([
    "/profile/assets",
    "/profile/assets/",
    "/profile/assets//",
    `/profile/assets/${ID}//`,
    `/profile/assets/${ID}/x`,
    "/profile/assets/a/b",
    `//profile/assets/${ID}`,
    `/PROFILE/assets/${ID}`,
    `/profile/Assets/${ID}`,
    `/profile/asset/${ID}`,
    `/profile/${ID}`,
    `/assets/${ID}`,
    `/map/profile/assets/${ID}`,
  ])("muestra la página no encontrada en %j", (pathname) => {
    expect(resolveRoute(pathname)).toBe("notFound");
  });

  it("no cambia el perfil", () => {
    expect(resolveRoute("/profile")).toBe("profile");
    expect(resolveRoute("/profile/")).toBe("redirectToProfile");
  });
});

describe("el alta de un bien", () => {
  it("se muestra en /profile/assets/new y normaliza la barra final", () => {
    expect(resolveRoute("/profile/assets/new")).toBe("newAsset");
    expect(resolveRoute("/profile/assets/new/")).toBe("redirectToNewAsset");
    expect(redirectTarget("/profile/assets/new/")).toBe("/profile/assets/new");
    expect(redirectTarget("/profile/assets/new")).toBeNull();
  });

  it("«new» no es el identificador de un bien", () => {
    expect(ownAssetIdOf("/profile/assets/new")).toBeNull();
  });
});

describe("ownAssetIdOf", () => {
  it("devuelve el segmento del bien, con o sin barra final", () => {
    expect(ownAssetIdOf(`/profile/assets/${ID}`)).toBe(ID);
    expect(ownAssetIdOf(`/profile/assets/${ID}/`)).toBe(ID);
    expect(ownAssetIdOf("/profile/assets/no-es-un-uuid")).toBe("no-es-un-uuid");
  });

  it.each(["/profile", "/profile/assets", "/profile/assets/", "/", `/map/assets/${ID}`, `/profile/assets/${ID}/x`, ""])(
    "devuelve null en %j",
    (pathname) => {
      expect(ownAssetIdOf(pathname)).toBeNull();
    },
  );
});

describe("ownAssetPath", () => {
  it("construye la dirección del bien propio y resuelve de vuelta al mismo id", () => {
    expect(ownAssetPath(ID)).toBe(`/profile/assets/${ID}`);
    expect(resolveRoute(ownAssetPath(ID))).toBe("ownAsset");
    expect(ownAssetIdOf(ownAssetPath(ID))).toBe(ID);
  });
});

describe("conversationIdOf", () => {
  it("devuelve el segmento de la conversación, con o sin barra final", () => {
    expect(conversationIdOf(`/messages/${ID}`)).toBe(ID);
    expect(conversationIdOf(`/messages/${ID}/`)).toBe(ID);
    expect(conversationIdOf("/messages/no-es-un-uuid")).toBe("no-es-un-uuid");
  });

  it.each(["/messages", "/messages/", "/", `/map/assets/${ID}`, `/messages/${ID}/x`, ""])(
    "devuelve null en %j",
    (pathname) => {
      expect(conversationIdOf(pathname)).toBeNull();
    },
  );
});

describe("conversationPath", () => {
  it("construye la dirección de la conversación y resuelve de vuelta al mismo id", () => {
    expect(conversationPath(ID)).toBe(`/messages/${ID}`);
    expect(resolveRoute(conversationPath(ID))).toBe("conversation");
    expect(conversationIdOf(conversationPath(ID))).toBe(ID);
  });
});

describe("isConversationId", () => {
  it("admite solo el UUID v4 en minúsculas con guiones", () => {
    expect(isConversationId(ID)).toBe(true);
  });

  it.each(["", "no-es-un-uuid", ID.toUpperCase(), ID.replaceAll("-", ""), ` ${ID}`, `${ID}\n`, "../messages"])(
    "rechaza %j",
    (id) => {
      expect(isConversationId(id)).toBe(false);
    },
  );
});

describe("assetIdOf", () => {
  it("devuelve el segmento de la ficha, con o sin barra final", () => {
    expect(assetIdOf(`/map/assets/${ID}`)).toBe(ID);
    expect(assetIdOf(`/map/assets/${ID}/`)).toBe(ID);
    expect(assetIdOf("/map/assets/no-es-un-uuid")).toBe("no-es-un-uuid");
  });

  it.each(["/map", "/", "/map/assets/", "/map/assets", "/profile", `/map/assets/${ID}/x`, ""])(
    "devuelve null en %j",
    (pathname) => {
      expect(assetIdOf(pathname)).toBeNull();
    },
  );
});

describe("assetPath", () => {
  it("construye la dirección de la ficha y resuelve de vuelta al mismo id", () => {
    expect(assetPath(ID)).toBe(`/map/assets/${ID}`);
    expect(resolveRoute(assetPath(ID))).toBe("assetDetail");
    expect(assetIdOf(assetPath(ID))).toBe(ID);
  });
});

describe("isAssetId", () => {
  it("admite solo el UUID v4 en minúsculas con guiones", () => {
    expect(isAssetId(ID)).toBe(true);
    expect(isAssetId("00000000-0000-4000-8000-000000000000")).toBe(true);
  });

  it.each([
    "",
    "no-es-un-uuid",
    ID.toUpperCase(),
    ID.replaceAll("-", ""),
    `{${ID}}`,
    ` ${ID}`,
    `${ID} `,
    `${ID}\n`,
    `${ID}0`,
    ID.slice(1),
    "6f0c1d52-8c1a-1b7e-9f55-2f6c2f0b7a10",
    "6f0c1d52-8c1a-4b7e-cf55-2f6c2f0b7a10",
    "../me/assets",
  ])("rechaza %j", (id) => {
    expect(isAssetId(id)).toBe(false);
  });
});

describe("redirectTarget", () => {
  it.each([
    ["/map/", "/map"],
    ["/register/", "/register"],
    ["/login/", "/login"],
    ["/legal/", "/legal"],
    ["/privacy/", "/privacy"],
    ["/profile/", "/profile"],
    ["/messages/", "/messages"],
    [`/messages/${ID}/`, `/messages/${ID}`],
    [`/profile/assets/${ID}/`, `/profile/assets/${ID}`],
    [`/map/assets/${ID}/`, `/map/assets/${ID}`],
    ["/map/assets/no-es-un-uuid/", "/map/assets/no-es-un-uuid"],
  ])("normaliza %j a %j", (pathname, target) => {
    expect(redirectTarget(pathname)).toBe(target);
  });

  it.each(["/", "/map", "/register", "/profile", "/messages", `/messages/${ID}`, `/profile/assets/${ID}`, `/map/assets/${ID}`, "/otra", "/map/assets/"])(
    "no redirige %j",
    (pathname) => {
      expect(redirectTarget(pathname)).toBeNull();
    },
  );
});

describe("movesFocusToZone", () => {
  it("no lleva el foco a la zona entre el mapa y la ficha, en ningún sentido", () => {
    expect(movesFocusToZone("/map", `/map/assets/${ID}`)).toBe(false);
    expect(movesFocusToZone(`/map/assets/${ID}`, "/map")).toBe(false);
    expect(movesFocusToZone(`/map/assets/${ID}`, "/map/assets/no-es-un-uuid")).toBe(false);
  });

  it("no lo lleva entre la bandeja y una conversación, en ningún sentido: lo hace la página", () => {
    expect(movesFocusToZone("/messages", `/messages/${ID}`)).toBe(false);
    expect(movesFocusToZone(`/messages/${ID}`, "/messages")).toBe(false);
    expect(movesFocusToZone(`/messages/${ID}`, "/messages/no-es-un-uuid")).toBe(false);
  });

  it("sí lo lleva al entrar o salir de la mensajería", () => {
    expect(movesFocusToZone("/map", "/messages")).toBe(true);
    expect(movesFocusToZone(`/messages/${ID}`, "/map")).toBe(true);
    expect(movesFocusToZone("/messages", "/profile")).toBe(true);
  });

  it("no lo lleva si la dirección no cambia", () => {
    expect(movesFocusToZone("/profile", "/profile")).toBe(false);
    expect(movesFocusToZone("/map", "/map")).toBe(false);
  });

  it.each([
    ["/", "/map"],
    ["/map", "/profile"],
    ["/profile", "/map"],
    ["/profile", `/profile/assets/${ID}`],
    [`/profile/assets/${ID}`, "/profile"],
    [`/map/assets/${ID}`, "/profile"],
    ["/login", `/map/assets/${ID}`],
    ["/map", "/otra"],
    ["/otra", "/map"],
  ])("sí lo lleva al ir de %j a %j", (previous, next) => {
    expect(movesFocusToZone(previous, next)).toBe(true);
  });
});
