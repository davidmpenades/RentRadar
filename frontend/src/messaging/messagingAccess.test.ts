import { describe, expect, it } from "vitest";

import { inboxWanted, messagingAccess, messagingLayout } from "./messagingAccess";

describe("messagingAccess", () => {
  it("con la sesión por comprobar espera: ni sale ni pide nada", () => {
    expect(messagingAccess("unknown")).toBe("wait");
  });

  it("sin sesión lleva a entrar", () => {
    expect(messagingAccess("anonymous")).toBe("leave");
  });

  it("con sesión muestra", () => {
    expect(messagingAccess("authenticated")).toBe("show");
  });
});

describe("messagingLayout", () => {
  it("en estrecho enseña una sola vista: la bandeja en /messages", () => {
    expect(messagingLayout("messages", false)).toEqual({ inbox: true, pane: "none" });
  });

  it("en estrecho enseña solo la conversación en /messages/<id>", () => {
    expect(messagingLayout("conversation", false)).toEqual({ inbox: false, pane: "conversation" });
  });

  it("en ancho enseña la bandeja y, sin conversación, el texto para elegir", () => {
    expect(messagingLayout("messages", true)).toEqual({ inbox: true, pane: "chooser" });
  });

  it("en ancho enseña la bandeja y la conversación a la vez", () => {
    expect(messagingLayout("conversation", true)).toEqual({ inbox: true, pane: "conversation" });
  });
});

describe("inboxWanted", () => {
  it("en estrecho con una conversación abierta la bandeja no se ve y no se pide", () => {
    expect(inboxWanted("show", messagingLayout("conversation", false))).toBe(false);
  });

  it("en estrecho en /messages se pide", () => {
    expect(inboxWanted("show", messagingLayout("messages", false))).toBe(true);
  });

  it("en ancho se pide con o sin conversación abierta", () => {
    expect(inboxWanted("show", messagingLayout("messages", true))).toBe(true);
    expect(inboxWanted("show", messagingLayout("conversation", true))).toBe(true);
  });

  it("sin acceso confirmado no se pide nada, se vea o no", () => {
    expect(inboxWanted("wait", messagingLayout("messages", true))).toBe(false);
    expect(inboxWanted("leave", messagingLayout("messages", false))).toBe(false);
  });
});
