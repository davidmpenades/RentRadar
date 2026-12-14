import { describe, expect, it } from "vitest";

import type { SessionStatus } from "../session/sessionState";
import { channelWanted, connectionNoticeVisible, rejectionFollowUp, sessionAfterCheck } from "./channelLifecycle";
import type { RealtimeStatus } from "./realtimeClient";

describe("channelWanted", () => {
  it.each<[SessionStatus, boolean]>([
    ["authenticated", true],
    ["anonymous", false],
    ["unknown", false],
  ])("con la sesión %s el canal abierto es %s", (status, wanted) => {
    expect(channelWanted(status)).toBe(wanted);
  });
});

describe("rejectionFollowUp", () => {
  it.each([4400, 4401, 4403])("con %i se comprueba la sesión por la vía normal", (code) => {
    expect(rejectionFollowUp(code)).toBe("checkSession");
  });

  it("con 4429 no se comprueba nada: la sesión sigue valiendo", () => {
    expect(rejectionFollowUp(4429)).toBe("none");
  });

  it("un código fuera de los rechazos conocidos tampoco la comprueba", () => {
    expect(rejectionFollowUp(4499)).toBe("none");
    expect(rejectionFollowUp(1006)).toBe("none");
  });
});

describe("sessionAfterCheck", () => {
  it("sin sesión en el servidor, la sesión caduca", () => {
    expect(sessionAfterCheck({ status: "anonymous" })).toBe("expire");
  });

  it("con sesión en el servidor se conserva: el rechazo no era de la sesión", () => {
    expect(sessionAfterCheck({ status: "authenticated", email: "a@b.c" })).toBe("keep");
  });
});

describe("connectionNoticeVisible", () => {
  it.each<[RealtimeStatus, boolean]>([
    ["down", true],
    ["open", false],
    ["off", false],
    // Un rechazo no es una caída que se vaya a recuperar: no se promete reconectar
    ["rejected", false],
  ])("con el canal %s el aviso es %s", (status, visible) => {
    expect(connectionNoticeVisible(status)).toBe(visible);
  });
});
