import { describe, expect, it } from "vitest";

import type { SessionStatus } from "../session/sessionState";
import { profileAccess } from "./profileState";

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
