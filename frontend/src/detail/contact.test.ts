import { describe, expect, it } from "vitest";

import type { Conversation, OpenOutcome } from "../api/messaging";
import { es } from "../i18n/es";
import {
  canRetryContact,
  contactAction,
  contactErrorText,
  contactPresentation,
  contactOutcome,
  contactReducer,
  INITIAL_CONTACT,
  type ContactError,
} from "./contact";

const CONVERSATION: Conversation = {
  id: "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10",
  role: "interested",
  other_display_name: null,
  other_party_deleted: false,
  asset: {
    id: "87508ffc-8a25-4c3f-8bb2-fecb7bab8957",
    title: "Patinete",
    category_slug: "scooter",
    photo_id: null,
    availability: "available",
  },
};

describe("contactAction", () => {
  it("con la sesión por comprobar no hace nada, ni siquiera llevar a entrar", () => {
    expect(contactAction("unknown", false)).toBe("ignore");
  });

  it("sin sesión lleva a entrar", () => {
    expect(contactAction("anonymous", false)).toBe("login");
  });

  it("con sesión abre la conversación", () => {
    expect(contactAction("authenticated", false)).toBe("open");
  });

  it.each(["unknown", "anonymous", "authenticated"] as const)("mientras se envía (%s) no hace nada", (status) => {
    expect(contactAction(status, true)).toBe("ignore");
  });
});

describe("contactReducer", () => {
  it("empieza sin envío ni error", () => {
    expect(INITIAL_CONTACT).toEqual({ sending: false, error: null });
  });

  it("al empezar marca el envío y borra el error anterior, para que un fallo igual vuelva a anunciarse", () => {
    const failed = contactReducer(INITIAL_CONTACT, { type: "failed", error: { kind: "network" } });
    expect(contactReducer(failed, { type: "started" })).toEqual({ sending: true, error: null });
  });

  it("un fallo deja de enviar y guarda el error", () => {
    const sending = contactReducer(INITIAL_CONTACT, { type: "started" });
    expect(contactReducer(sending, { type: "failed", error: { kind: "own" } })).toEqual({
      sending: false,
      error: { kind: "own" },
    });
  });

  it("al acabar bien deja de enviar", () => {
    const sending = contactReducer(INITIAL_CONTACT, { type: "started" });
    expect(contactReducer(sending, { type: "settled" })).toEqual({ sending: false, error: null });
  });
});

describe("contactOutcome", () => {
  it("crear lleva a la conversación", () => {
    const outcome: OpenOutcome = { kind: "created", conversation: CONVERSATION };
    expect(contactOutcome(outcome)).toEqual({ kind: "go", conversationId: CONVERSATION.id });
  });

  it("reabrir lleva a la misma conversación", () => {
    const outcome: OpenOutcome = { kind: "reopened", conversation: CONVERSATION };
    expect(contactOutcome(outcome)).toEqual({ kind: "go", conversationId: CONVERSATION.id });
  });

  it("la sesión caducada se pasa a quien decide", () => {
    expect(contactOutcome({ kind: "expired" })).toEqual({ kind: "expired" });
  });

  it("el bien propio se distingue por su motivo", () => {
    expect(contactOutcome({ kind: "rejected", codes: ["asset_is_own"] })).toEqual({
      kind: "error",
      error: { kind: "own" },
    });
  });

  it("otro rechazo del servidor es un error genérico, no «bien propio»", () => {
    expect(contactOutcome({ kind: "rejected", codes: ["asset_id_invalid"] })).toEqual({
      kind: "error",
      error: { kind: "other" },
    });
    expect(contactOutcome({ kind: "rejected", codes: ["unknown"] })).toEqual({ kind: "error", error: { kind: "other" } });
  });

  it("un bien que no existe, no se ve o no está disponible se dice como no disponible", () => {
    expect(contactOutcome({ kind: "notFound" })).toEqual({ kind: "error", error: { kind: "unavailable" } });
  });

  it("el límite lleva los segundos de espera", () => {
    expect(contactOutcome({ kind: "throttled", retryAfterSeconds: 5400 })).toEqual({
      kind: "error",
      error: { kind: "throttled", seconds: 5400 },
    });
  });

  it.each(["network", "timeout", "server"] as const)("el fallo %s conserva su motivo", (reason) => {
    expect(contactOutcome({ kind: "failed", reason })).toEqual({ kind: "error", error: { kind: reason } });
  });

  it.each(["csrf", "request", "invalid", "tooLarge", "unexpected"] as const)(
    "el fallo %s es un error genérico",
    (reason) => {
      expect(contactOutcome({ kind: "failed", reason })).toEqual({ kind: "error", error: { kind: "other" } });
    },
  );
});

describe("contactErrorText", () => {
  it("dice cada error en castellano", () => {
    const texts = (
      [
        { kind: "own" },
        { kind: "unavailable" },
        { kind: "network" },
        { kind: "timeout" },
        { kind: "server" },
        { kind: "other" },
      ] satisfies ContactError[]
    ).map(contactErrorText);
    expect(texts).toEqual([
      "Este bien es tuyo: no puedes escribirte a ti mismo.",
      "Este bien no está disponible.",
      es.detail.errors.network,
      es.detail.errors.timeout,
      es.detail.errors.server,
      es.detail.errors.unexpected,
    ]);
  });

  it.each([
    [1, "1 minuto"],
    [59, "1 minuto"],
    [60, "1 minuto"],
    [61, "2 minutos"],
    [3000, "50 minutos"],
    [3600, "1 hora"],
    [3601, "2 horas"],
    [5400, "2 horas"],
    [86_400, "24 horas"],
  ])("el límite con %i s dice «dentro de %s»", (seconds, wait) => {
    expect(contactErrorText({ kind: "throttled", seconds })).toBe(
      `Has abierto muchas conversaciones hoy. Inténtalo dentro de ${wait}.`,
    );
  });
});

describe("canRetryContact", () => {
  it.each(["network", "timeout", "server", "other"] as const)("el error %s se puede reintentar", (kind) => {
    expect(canRetryContact({ kind })).toBe(true);
  });

  it.each([{ kind: "own" }, { kind: "unavailable" }, { kind: "throttled", seconds: 60 }] satisfies ContactError[])(
    "reintentar $kind no cambiaría nada",
    (error) => {
      expect(canRetryContact(error)).toBe(false);
    },
  );
});

describe("contactPresentation", () => {
  it("sin sesión el botón está activo y no hay mensaje", () => {
    expect(contactPresentation("anonymous", INITIAL_CONTACT)).toEqual({ ariaDisabled: false, message: "", canRetry: false });
  });

  it("con la sesión por comprobar el botón lleva aria-disabled", () => {
    expect(contactPresentation("unknown", INITIAL_CONTACT).ariaDisabled).toBe(true);
  });

  it("mientras se envía lleva aria-disabled", () => {
    expect(contactPresentation("authenticated", { sending: true, error: null }).ariaDisabled).toBe(true);
  });

  it("con un error dice el texto y ofrece reintentar solo si sirve", () => {
    expect(contactPresentation("authenticated", { sending: false, error: { kind: "server" } })).toEqual({
      ariaDisabled: false,
      message: es.detail.errors.server,
      canRetry: true,
    });
    expect(contactPresentation("authenticated", { sending: false, error: { kind: "own" } })).toMatchObject({
      message: "Este bien es tuyo: no puedes escribirte a ti mismo.",
      canRetry: false,
    });
  });
});
