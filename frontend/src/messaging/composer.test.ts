import { describe, expect, it } from "vitest";

import type { Message, SendOutcome } from "../api/messaging";
import { es } from "../i18n/es";
import {
  composerFailure,
  composerKeyAction,
  composerReducer,
  INITIAL_COMPOSER,
  isSendable,
  prepareSend,
  type ComposerState,
} from "./composer";

const ID_A = "11111111-1111-4111-8111-111111111111";
const ID_B = "22222222-2222-4222-8222-222222222222";

const message: Message = { id: ID_A, text: "hola", created_at: "2026-12-12T10:00:00Z", from_me: true };

const typed = (text: string, extra: Partial<ComposerState> = {}): ComposerState => ({ ...INITIAL_COMPOSER, text, ...extra });

describe("composerKeyAction", () => {
  it("Intro sin Mayús envía", () => {
    expect(composerKeyAction({ key: "Enter", shiftKey: false, isComposing: false })).toBe("send");
  });

  it("Mayús+Intro deja el salto de línea", () => {
    expect(composerKeyAction({ key: "Enter", shiftKey: true, isComposing: false })).toBe("newline");
  });

  it("Intro durante una composición IME no envía", () => {
    expect(composerKeyAction({ key: "Enter", shiftKey: false, isComposing: true })).toBe("none");
    expect(composerKeyAction({ key: "Enter", shiftKey: true, isComposing: true })).toBe("none");
  });

  it("cualquier otra tecla no hace nada", () => {
    expect(composerKeyAction({ key: "a", shiftKey: false, isComposing: false })).toBe("none");
    expect(composerKeyAction({ key: "Tab", shiftKey: false, isComposing: false })).toBe("none");
  });
});

describe("isSendable", () => {
  it.each(["", " ", "\n", " \n\t "])("no admite el texto vacío o de espacios %j", (text) => {
    expect(isSendable(text)).toBe(false);
  });

  it("admite un texto con algo escrito", () => {
    expect(isSendable("hola")).toBe(true);
    expect(isSendable("  hola \n")).toBe(true);
  });
});

describe("prepareSend", () => {
  it("con texto, envía con el id nuevo", () => {
    expect(prepareSend(typed("hola"), ID_A)).toEqual({ kind: "send", clientId: ID_A, text: "hola" });
  });

  it("conserva el texto tal cual, sin recortarlo", () => {
    expect(prepareSend(typed("  hola\n"), ID_A)).toEqual({ kind: "send", clientId: ID_A, text: "  hola\n" });
  });

  it("reutiliza el id del intento anterior en un reintento", () => {
    expect(prepareSend(typed("hola", { clientId: ID_A }), ID_B)).toEqual({ kind: "send", clientId: ID_A, text: "hola" });
  });

  it("sin texto válido no envía y lo dice", () => {
    expect(prepareSend(typed("  \n"), ID_A)).toEqual({ kind: "empty" });
  });

  it("mientras se envía, un segundo envío se ignora", () => {
    expect(prepareSend(typed("hola", { clientId: ID_A, sending: true }), ID_B)).toEqual({ kind: "ignore" });
  });
});

describe("composerReducer", () => {
  it("escribir cambia el texto y borra el error", () => {
    const state = composerReducer(typed("ho", { error: "network" }), { type: "edit", text: "hol" });

    expect(state.text).toBe("hol");
    expect(state.error).toBeNull();
  });

  it("editar el texto de un intento cambia el id; dejarlo igual lo conserva", () => {
    const failed = typed("hola", { clientId: ID_A, error: "network" });

    expect(composerReducer(failed, { type: "edit", text: "hola!" }).clientId).toBeNull();
    expect(composerReducer(failed, { type: "edit", text: "hola" }).clientId).toBe(ID_A);
  });

  it("no admite ediciones mientras se envía", () => {
    const sending = typed("hola", { clientId: ID_A, sending: true });

    expect(composerReducer(sending, { type: "edit", text: "otra cosa" })).toBe(sending);
  });

  it("al empezar el envío queda enviando con su id y sin error", () => {
    const state = composerReducer(typed("hola", { error: "network" }), { type: "started", clientId: ID_A });

    expect(state).toEqual({ text: "hola", clientId: ID_A, sending: true, error: null });
  });

  it("un fallo conserva el texto y el id para reintentar", () => {
    const sending = typed("hola", { clientId: ID_A, sending: true });
    const state = composerReducer(sending, { type: "failed", error: "network" });

    expect(state).toEqual({ text: "hola", clientId: ID_A, sending: false, error: "network" });
  });

  it("un reintento tras el fallo envía el mismo id y, tras editar, otro", () => {
    let state = composerReducer(typed("hola"), { type: "started", clientId: ID_A });
    state = composerReducer(state, { type: "failed", error: "timeout" });
    const retry = prepareSend(state, ID_B);

    expect(retry).toEqual({ kind: "send", clientId: ID_A, text: "hola" });

    const edited = composerReducer(state, { type: "edit", text: "hola de nuevo" });
    expect(prepareSend(edited, ID_B)).toEqual({ kind: "send", clientId: ID_B, text: "hola de nuevo" });
  });

  it("al acertar vacía el texto y suelta el id", () => {
    const sending = typed("hola", { clientId: ID_A, sending: true });

    expect(composerReducer(sending, { type: "succeeded" })).toEqual(INITIAL_COMPOSER);
  });

  it("enviar vacío deja el error «empty» sin enviar", () => {
    expect(composerReducer(typed(" "), { type: "emptySubmitted" }).error).toBe("empty");
  });
});

describe("composerFailure", () => {
  const sent = (outcome: SendOutcome) => composerFailure(outcome);

  it("201 y 200 son un envío hecho", () => {
    expect(sent({ kind: "created", message })).toEqual({ kind: "sent", message });
    expect(sent({ kind: "duplicate", message })).toEqual({ kind: "sent", message });
  });

  it("el 429 es «throttled»", () => {
    expect(sent({ kind: "throttled", retryAfterSeconds: 12 })).toEqual({ kind: "failed", error: "throttled" });
  });

  it.each(["text_invisible", "text_too_long", "text_forbidden_character"] as const)("el rechazo %s dice su motivo", (code) => {
    expect(sent({ kind: "rejected", codes: [code] })).toEqual({ kind: "failed", error: code });
  });

  it("un rechazo por el id o desconocido es un fallo genérico", () => {
    expect(sent({ kind: "rejected", codes: ["client_id_reused"] })).toEqual({ kind: "failed", error: "other" });
    expect(sent({ kind: "rejected", codes: ["unknown"] })).toEqual({ kind: "failed", error: "other" });
  });

  it("de varios motivos, enseña el del texto", () => {
    expect(sent({ kind: "rejected", codes: ["client_id_invalid", "text_too_long"] })).toEqual({
      kind: "failed",
      error: "text_too_long",
    });
  });

  it.each([
    ["network", "network"],
    ["timeout", "timeout"],
    ["server", "server"],
    ["csrf", "other"],
    ["request", "other"],
    ["invalid", "other"],
    ["tooLarge", "other"],
  ] as const)("el fallo %s se dice como %s", (reason, error) => {
    expect(sent({ kind: "failed", reason })).toEqual({ kind: "failed", error });
  });

  it("un error inesperado es genérico", () => {
    expect(composerFailure({ kind: "failed", reason: "unexpected" })).toEqual({ kind: "failed", error: "other" });
  });

  it("la sesión caducada y el 404 tienen su texto", () => {
    expect(sent({ kind: "expired" })).toEqual({ kind: "failed", error: "expired" });
    expect(sent({ kind: "notFound" })).toEqual({ kind: "failed", error: "notFound" });
  });

  it("todos los errores tienen su texto en castellano", () => {
    const errors = ["empty", "throttled", "text_invisible", "text_too_long", "text_forbidden_character", "network", "timeout", "server", "expired", "notFound", "other"] as const;
    for (const error of errors) expect(es.messaging.composer.errors[error].length).toBeGreaterThan(0);
  });

  it("los dos textos de la maqueta son literales", () => {
    expect(es.messaging.composer.errors.empty).toBe("Escribe algo antes de enviar.");
    expect(es.messaging.composer.errors.throttled).toBe("Has enviado muchos mensajes seguidos. Espera un minuto.");
  });
});
