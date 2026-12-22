import { describe, expect, it } from "vitest";

import type { OwnAsset, OwnAssetsOutcome } from "../api/ownAssets";
import { es } from "../i18n/es";
import type { SessionStatus } from "../session/sessionState";
import { ownAssetsStatusText, ownAssetsView, keptPageAccess, profileAccess, type OwnAssetsView } from "./profileState";

const asset = (title = "Kayak doble"): OwnAsset => ({
  public_id: crypto.randomUUID(),
  title,
  category_slug: "kayak",
  category_name: "Kayak",
  price: "12.50",
  currency: "EUR",
  price_unit: "day",
  status: "active",
  photos: [],
  location_is_municipality_center: false,
});

describe("profileAccess", () => {
  it.each<[SessionStatus, ReturnType<typeof profileAccess>]>([
    // Sin saber si hay sesión no se sale ni se pide nada: una carga directa no rebota
    ["unknown", "wait"],
    ["anonymous", "leave"],
    ["authenticated", "show"],
  ])("con el estado %s la página decide %s", (status, access) => {
    expect(profileAccess(status)).toBe(access);
  });
});

describe("ownAssetsView", () => {
  it("una lista vacía y completa es el estado vacío", () => {
    expect(ownAssetsView({ kind: "loaded", list: { results: [], incomplete: false } })).toEqual({ kind: "empty" });
  });

  it("una lista con bienes son los resultados, con su aviso de que hay más", () => {
    const assets = [asset(), asset("Tienda")];
    expect(ownAssetsView({ kind: "loaded", list: { results: assets, incomplete: false } })).toEqual({
      kind: "results",
      assets,
      incomplete: false,
    });
    expect(ownAssetsView({ kind: "loaded", list: { results: assets, incomplete: true } })).toEqual({
      kind: "results",
      assets,
      incomplete: true,
    });
  });

  it.each(["network", "timeout", "server", "throttled", "invalid"] as const)(
    "un fallo %s es un error con su motivo y sin datos",
    (reason) => {
      expect(ownAssetsView({ kind: "failed", reason })).toEqual({ kind: "error", failure: reason });
    },
  );

  it("la sesión caducada no es un estado de la lista: lo decide la página", () => {
    const outcome: OwnAssetsOutcome = { kind: "expired" };
    expect(ownAssetsView(outcome)).toEqual({ kind: "expired" });
  });
});

describe("ownAssetsStatusText", () => {
  const text = (view: OwnAssetsView) => ownAssetsStatusText(view);

  it("cada estado tiene su texto", () => {
    expect(text({ kind: "loading" })).toBe("Cargando los bienes…");
    expect(text({ kind: "empty" })).toBe("Esta cuenta aún no tiene bienes.");
  });

  it("con un bien, «1 bien»; con varios, el recuento", () => {
    expect(text({ kind: "results", assets: [asset()], incomplete: false })).toBe("1 bien");
    expect(text({ kind: "results", assets: [asset(), asset(), asset()], incomplete: false })).toBe("3 bienes");
  });

  it("con más de los que caben, avisa con el recuento de los que se muestran", () => {
    const assets = Array.from({ length: 200 }, () => asset());
    expect(text({ kind: "results", assets, incomplete: true })).toBe(
      "Se muestran los 200 bienes más recientes. La cuenta tiene más.",
    );
  });

  it("cada motivo de error tiene su mensaje, distinto de los demás", () => {
    const failures = ["network", "timeout", "server", "throttled", "invalid", "unexpected"] as const;
    const texts = failures.map((failure) => text({ kind: "error", failure }));
    expect(new Set(texts).size).toBe(failures.length);
    expect(text({ kind: "error", failure: "network" })).toBe(es.profile.errors.network);
    expect(texts.every((message) => message.length > 0)).toBe(true);
  });
});

describe("una página con trabajo a medias", () => {
  it("si la sesión caduca sigue abierta: se perdería lo escrito o las fotos en cola", () => {
    expect(keptPageAccess("anonymous", { hasContent: true, signedOut: false })).toBe("show");
  });

  it("si la persona cierra la sesión se sale: no puede quedar a la vista", () => {
    expect(keptPageAccess("anonymous", { hasContent: true, signedOut: true })).toBe("leave");
  });

  it("sin haber llegado a cargar, una sesión caducada lleva a entrar", () => {
    expect(keptPageAccess("anonymous", { hasContent: false, signedOut: false })).toBe("leave");
  });

  it("con sesión o sin saberlo aún decide como cualquier página privada", () => {
    expect(keptPageAccess("authenticated", { hasContent: false, signedOut: false })).toBe("show");
    expect(keptPageAccess("unknown", { hasContent: false, signedOut: false })).toBe("wait");
  });
});
