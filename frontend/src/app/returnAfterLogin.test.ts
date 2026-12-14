import { describe, expect, it } from "vitest";

import { afterLoginDestination, leaveAfterLogin, loginPathFor, proposalSurvives, validReturnPath } from "./returnAfterLogin";

const ID = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";

describe("validReturnPath", () => {
  it.each([
    "/",
    "/map",
    "/messages",
    `/messages/${ID}`,
    `/map/assets/${ID}`,
    "/map?x=1",
    "/messages#x",
    "/a/b/c",
  ])("acepta la ruta relativa %j", (path) => {
    expect(validReturnPath(path)).toBe(path);
  });

  it.each([
    ["dos barras (mismo esquema, otro host)", "//evil.example"],
    ["dos barras con ruta", "//evil.example/map"],
    ["esquema https", "https://evil.example"],
    ["esquema http", "http://evil.example/map"],
    ["barra invertida tras la barra", "/\\evil.example"],
    ["barra invertida al inicio", "\\\\evil.example"],
    ["barra invertida en medio", "/map\\x"],
    ["esquema javascript", "javascript:alert(1)"],
    ["esquema data", "data:text/html,x"],
    ["sin barra inicial", "map"],
    ["vacío", ""],
    ["espacio antes de la barra", " /map"],
    ["tabulador que el navegador elimina", "/\t/evil.example"],
    ["salto de línea que el navegador elimina", "/\n/evil.example"],
    ["retorno de carro", "/map\r"],
    ["nulo", "/map\u0000"],
    ["supresión", "/map\u007f"],
    ["control C1", "/map\u0085"],
  ])("rechaza %s: %j", (_label, raw) => {
    expect(validReturnPath(raw)).toBeNull();
  });

  it.each([null, undefined, 3, {}, ["/map"]])("rechaza lo que no es una cadena: %j", (raw) => {
    expect(validReturnPath(raw)).toBeNull();
  });
});

describe("loginPathFor", () => {
  it("lleva el destino codificado en next", () => {
    expect(loginPathFor(`/map/assets/${ID}`)).toBe(`/login?next=${encodeURIComponent(`/map/assets/${ID}`)}`);
  });

  it("codifica la consulta y el fragmento del destino para que no se mezclen con los de la entrada", () => {
    const query = new URLSearchParams(loginPathFor("/map?x=1&y=2#z").split("?")[1]);
    expect(query.get("next")).toBe("/map?x=1&y=2#z");
  });

  it.each(["//evil.example", "https://evil.example", "/\\evil.example", "javascript:alert(1)", "/\t/evil.example", ""])(
    "con un destino no válido (%j) deja la entrada a secas",
    (path) => {
      expect(loginPathFor(path)).toBe("/login");
    },
  );
});

const asQuery = (next: string) => `?next=${encodeURIComponent(next)}`;

// El destino sin propuesta: lo que antes devolvía returnDestination
const destination = (search: string) => afterLoginDestination(search, false).path;

describe("afterLoginDestination sin propuesta", () => {
  it.each([`/map/assets/${ID}`, `/messages/${ID}`, "/messages", "/map?x=1"])("vuelve a %j si viene en next", (path) => {
    expect(destination(asQuery(path))).toBe(path);
  });

  it("acepta next sin codificar, como lo escribiría una persona", () => {
    expect(destination(`?next=/map/assets/${ID}`)).toBe(`/map/assets/${ID}`);
  });

  it.each(["", "?", "?next=", "?other=/messages", "?nexts=/messages"])("sin next (%j) el destino es /map", (search) => {
    expect(destination(search)).toBe("/map");
  });

  it.each([
    ["dos barras", "//evil.example"],
    ["esquema https", "https://evil.example"],
    ["barra invertida", "/\\evil.example"],
    ["esquema javascript", "javascript:alert(1)"],
    ["tabulador", "/\t/evil.example"],
    ["salto de línea", "/\n/evil.example"],
    ["nulo", "/map\u0000"],
  ])("ignora un next con %s y va a /map", (_label, next) => {
    expect(destination(asQuery(next))).toBe("/map");
  });

  it.each([
    ["dos barras codificadas", "?next=%2F%2Fevil.example"],
    ["dos barras con la barra codificada y la segunda en claro", "?next=%2F/evil.example"],
    ["barra invertida codificada", "?next=%2F%5Cevil.example"],
    ["tabulador codificado", "?next=%2F%09%2Fevil.example"],
    ["salto de línea codificado", "?next=%2F%0A%2Fevil.example"],
    ["esquema con los dos puntos codificados", "?next=https%3A%2F%2Fevil.example"],
    ["destino codificado dos veces (no empieza por barra)", "?next=%252F%252Fevil.example"],
  ])("ignora un next con %s y va a /map", (_label, search) => {
    expect(destination(search)).toBe("/map");
  });

  it("con varios next manda el primero, y si no vale no busca otro", () => {
    expect(destination("?next=%2F%2Fevil.example&next=%2Fmessages")).toBe("/map");
    expect(destination("?next=%2Fmessages&next=%2F%2Fevil.example")).toBe("/messages");
  });
});

describe("leaveAfterLogin", () => {
  function fakeNavigator(search: string) {
    const replaced: string[] = [];
    return {
      replaced,
      navigator: { getSearch: () => search, replace: (path: string) => replaced.push(path) },
    };
  }

  it("navega con replace al destino de la dirección en el momento de salir", () => {
    const { navigator, replaced } = fakeNavigator(asQuery(`/map/assets/${ID}`));
    leaveAfterLogin(navigator, false);
    expect(replaced).toEqual([`/map/assets/${ID}`]);
  });

  it("con una conversación como destino vuelve a ella", () => {
    const { navigator, replaced } = fakeNavigator(asQuery(`/messages/${ID}`));
    leaveAfterLogin(navigator, false);
    expect(replaced).toEqual([`/messages/${ID}`]);
  });

  it("sin next el destino sigue siendo /map", () => {
    const { navigator, replaced } = fakeNavigator("");
    leaveAfterLogin(navigator, false);
    expect(replaced).toEqual(["/map"]);
  });

  it.each([
    "//evil.example",
    "https://evil.example",
    "/\\evil.example",
    "javascript:alert(1)",
    "/\t/evil.example",
    "/map\u0000",
  ])("con el destino %j no sale a ningún sitio ajeno: va a /map", (next) => {
    const { navigator, replaced } = fakeNavigator(asQuery(next));
    leaveAfterLogin(navigator, false);
    expect(replaced).toEqual(["/map"]);
  });
});

describe("afterLoginDestination: la propuesta del alias", () => {
  it("con una cuenta sin decidir y sin destino pedido va al perfil con la propuesta", () => {
    expect(afterLoginDestination("", true)).toEqual({ path: "/profile", proposal: true });
  });

  it("con una cuenta que ya decidió va al mapa sin propuesta", () => {
    expect(afterLoginDestination("", false)).toEqual({ path: "/map", proposal: false });
  });

  it("un destino válido pedido manda y aplaza la propuesta", () => {
    expect(afterLoginDestination(asQuery(`/messages/${ID}`), true)).toEqual({
      path: `/messages/${ID}`,
      proposal: false,
    });
  });

  it.each(["//evil.example", "https://evil.example", "/\\evil.example", "/map\u0000"])(
    "un destino no válido (%j) no aplaza la propuesta ni sale del sitio",
    (next) => {
      expect(afterLoginDestination(asQuery(next), true)).toEqual({ path: "/profile", proposal: true });
    },
  );
});

describe("leaveAfterLogin con propuesta", () => {
  it("va al perfil con replace y dice que la propuesta sigue", () => {
    const replaced: string[] = [];
    const navigator = { getSearch: () => "", replace: (path: string) => replaced.push(path) };

    expect(leaveAfterLogin(navigator, true)).toBe(true);
    expect(replaced).toEqual(["/profile"]);
  });

  it("con un destino pedido dice que la propuesta no sigue", () => {
    const replaced: string[] = [];
    const navigator = { getSearch: () => asQuery(`/messages/${ID}`), replace: (path: string) => replaced.push(path) };

    expect(leaveAfterLogin(navigator, true)).toBe(false);
    expect(replaced).toEqual([`/messages/${ID}`]);
  });
});

describe("proposalSurvives", () => {
  it.each(["profile", "redirectToProfile"] as const)("la ruta %s conserva la propuesta", (route) => {
    expect(proposalSurvives(route)).toBe(true);
  });

  it.each(["home", "map", "assetDetail", "login", "register", "legal", "privacy", "messages", "conversation", "notFound"] as const)(
    "la ruta %s la deja atrás",
    (route) => {
      expect(proposalSurvives(route)).toBe(false);
    },
  );
});
