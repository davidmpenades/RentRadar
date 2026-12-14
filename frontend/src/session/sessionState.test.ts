import { describe, expect, it, vi } from "vitest";

import type { FailureReason, LoginOutcome, LogoutOutcome, RegisterOutcome, WhoAmIResult } from "../api/session";
import { es } from "../i18n/es";
import {
  authenticatedResult,
  dismissResult,
  loadSessionStatus,
  expiredResult,
  logoutResult,
  sessionAfterWhoAmI,
  settleUnexpected,
  shouldLeaveAuthForm,
  topBarAction,
  withoutProposal,
  type SessionSnapshot,
  type SessionStatus,
} from "./sessionState";

const EMAIL = "ana@example.com";
const ANONYMOUS: WhoAmIResult = { status: "anonymous" };
const AUTHENTICATED: WhoAmIResult = { status: "authenticated", email: EMAIL };
const WHO_AM_I_RESULTS: WhoAmIResult[] = [ANONYMOUS, AUTHENTICATED];

const FAILURE_REASONS: FailureReason[] = ["csrf", "request", "network", "server", "invalid", "timeout"];

function abortError() {
  return new DOMException("The operation was aborted.", "AbortError");
}

describe("topBarAction", () => {
  it.each<[SessionStatus, ReturnType<typeof topBarAction>]>([
    ["unknown", "none"],
    ["anonymous", "anonymous"],
    ["authenticated", "account"],
  ])("con el estado %s la barra muestra %s", (status, action) => {
    expect(topBarAction(status)).toBe(action);
  });
});

describe("sessionAfterWhoAmI: la respuesta de quién soy solo decide el arranque", () => {
  it("en unknown sin sesión se aplica anonymous", () => {
    expect(sessionAfterWhoAmI({ status: "unknown" }, ANONYMOUS)).toEqual(ANONYMOUS);
  });

  it("con sesión, el email de quién soy es el que se guarda y no hay propuesta", () => {
    expect(sessionAfterWhoAmI({ status: "unknown" }, AUTHENTICATED)).toEqual({
      status: "authenticated",
      email: EMAIL,
      proposeDisplayName: false,
    });
  });

  it("una respuesta sin sesión que llega tras entrar no deshace la entrada", () => {
    const current: SessionSnapshot = { status: "authenticated", email: EMAIL, proposeDisplayName: true };
    expect(sessionAfterWhoAmI(current, ANONYMOUS)).toBe(current);
  });

  it("una respuesta con sesión que llega tras salir no devuelve el email ni vuelve a mostrar el avatar", () => {
    const current: SessionSnapshot = { status: "anonymous" };
    expect(sessionAfterWhoAmI(current, AUTHENTICATED)).toBe(current);
  });

  it("una respuesta con otra cuenta que llega con la sesión ya abierta no cambia el email", () => {
    const current: SessionSnapshot = { status: "authenticated", email: EMAIL, proposeDisplayName: true };
    expect(sessionAfterWhoAmI(current, { status: "authenticated", email: "otra@example.com" })).toBe(current);
  });
});

describe("loadSessionStatus", () => {
  it.each(WHO_AM_I_RESULTS)("devuelve %o sin registrar nada", async (result) => {
    const logError = vi.fn();
    const whoAmI = vi.fn(async () => result);

    await expect(loadSessionStatus({ whoAmI, signal: new AbortController().signal, logError })).resolves.toBe(result);
    expect(logError).not.toHaveBeenCalled();
  });

  it("pasa a quién soy la señal que recibe", async () => {
    const controller = new AbortController();
    const whoAmI = vi.fn<(signal?: AbortSignal) => Promise<WhoAmIResult>>(async () => ANONYMOUS);

    await loadSessionStatus({ whoAmI, signal: controller.signal, logError: vi.fn() });

    expect(whoAmI).toHaveBeenCalledExactlyOnceWith(controller.signal);
  });

  it("un rechazo que no es una cancelación es un fallo del código: sin sesión y registrado una vez", async () => {
    const failure = new RangeError("fallo del código");
    const logError = vi.fn();

    const result = await loadSessionStatus({
      whoAmI: async () => {
        throw failure;
      },
      signal: new AbortController().signal,
      logError,
    });

    expect(result).toEqual(ANONYMOUS);
    expect(logError).toHaveBeenCalledExactlyOnceWith(failure);
  });

  it("un AbortError sin que la señal propia se haya cancelado tampoco se calla", async () => {
    const failure = abortError();
    const logError = vi.fn();

    const result = await loadSessionStatus({
      whoAmI: async () => {
        throw failure;
      },
      signal: new AbortController().signal,
      logError,
    });

    expect(result).toEqual(ANONYMOUS);
    expect(logError).toHaveBeenCalledExactlyOnceWith(failure);
  });

  it("cancelada y rechazada con su AbortError: null y sin registrar nada", async () => {
    const controller = new AbortController();
    const logError = vi.fn();

    const result = await loadSessionStatus({
      whoAmI: async (signal) => {
        controller.abort();
        signal?.throwIfAborted();
        return ANONYMOUS;
      },
      signal: controller.signal,
      logError,
    });

    expect(result).toBeNull();
    expect(logError).not.toHaveBeenCalled();
  });

  it("cancelada y rechazada con otro error: null y sin registrar nada", async () => {
    const controller = new AbortController();
    const logError = vi.fn();

    const result = await loadSessionStatus({
      whoAmI: async () => {
        controller.abort();
        throw new RangeError("después de cancelar");
      },
      signal: controller.signal,
      logError,
    });

    expect(result).toBeNull();
    expect(logError).not.toHaveBeenCalled();
  });

  it.each(WHO_AM_I_RESULTS)(
    "cancelada y resuelta después con %o: null, el resultado no se aplica",
    async (late) => {
      const controller = new AbortController();
      const logError = vi.fn();

      const result = await loadSessionStatus({
        whoAmI: async () => {
          controller.abort();
          return late;
        },
        signal: controller.signal,
        logError,
      });

      expect(result).toBeNull();
      expect(logError).not.toHaveBeenCalled();
    },
  );
});

describe("logoutResult", () => {
  it("al salir: sin sesión, anuncia «Has salido», foco en Entrar y sin aviso", () => {
    expect(logoutResult({ kind: "loggedOut" })).toEqual({
      endsSession: true,
      announcement: es.session.loggedOut,
      focus: "login",
      notice: null,
    });
    expect(es.session.loggedOut).toBe("Has salido");
  });

  it.each(FAILURE_REASONS)(
    "con failed(%s): la sesión sigue, foco en el botón de la cuenta y el aviso, que se anuncia solo",
    (reason) => {
      const outcome: LogoutOutcome = { kind: "failed", reason };
      expect(logoutResult(outcome)).toEqual({
        endsSession: false,
        announcement: null,
        focus: "account",
        notice: "logout_failed",
      });
    },
  );

  it("un fallo del código da el mismo resultado que cualquier otro fallo", () => {
    expect(logoutResult({ kind: "failed", reason: "unexpected" })).toEqual(
      logoutResult({ kind: "failed", reason: "network" }),
    );
  });

  it("el texto del aviso y el de su botón son los de la spec", () => {
    expect(es.session.logoutFailed).toBe("No se ha podido salir. Inténtalo de nuevo.");
    expect(es.session.retry).toBe("Reintentar");
  });

  it("el botón que cierra el aviso sale del catálogo", () => {
    expect(es.session.dismiss).toBe("Cerrar aviso");
  });
});

describe("dismissResult", () => {
  it("retira el aviso y devuelve el foco al botón de la cuenta, sin tocar la sesión ni el anuncio", () => {
    expect(dismissResult()).toStrictEqual({ notice: null, focus: "account" });
  });
});

describe("la propuesta del alias en la sesión", () => {
  it("entrar con una cuenta sin decidir guarda la propuesta", () => {
    expect(authenticatedResult("loggedIn", EMAIL, true).session).toEqual({
      status: "authenticated",
      email: EMAIL,
      proposeDisplayName: true,
    });
  });

  it("cerrar la propuesta deja la sesión abierta con el mismo email", () => {
    const open: SessionSnapshot = { status: "authenticated", email: EMAIL, proposeDisplayName: true };

    expect(withoutProposal(open)).toEqual({ status: "authenticated", email: EMAIL, proposeDisplayName: false });
  });

  it("cerrarla sin propuesta, sin sesión o con la sesión por comprobar no cambia nada", () => {
    const closed: SessionSnapshot = { status: "authenticated", email: EMAIL, proposeDisplayName: false };

    expect(withoutProposal(closed)).toBe(closed);
    expect(withoutProposal({ status: "anonymous" })).toEqual({ status: "anonymous" });
    expect(withoutProposal({ status: "unknown" })).toEqual({ status: "unknown" });
  });

  it("la caducidad olvida la sesión entera, y con ella la propuesta", () => {
    expect(expiredResult().session).toEqual({ status: "anonymous" });
  });
});

describe("authenticatedResult: lo que hace markAuthenticated", () => {
  it("con loggedIn pasa a la sesión abierta con su email y anuncia su texto", () => {
    expect(authenticatedResult("loggedIn", EMAIL, false)).toEqual({
      session: { status: "authenticated", email: EMAIL, proposeDisplayName: false },
      announcement: es.session.loggedIn,
    });
    expect(es.session.loggedIn).toBe("Has entrado.");
  });

  it("la respuesta de quién soy del arranque que llega después no la deshace ni cambia el email", () => {
    const { session } = authenticatedResult("loggedIn", EMAIL, true);
    expect(sessionAfterWhoAmI(session, ANONYMOUS)).toBe(session);
    expect(sessionAfterWhoAmI(session, { status: "authenticated", email: "otra@example.com" })).toBe(session);
  });

  it("el registro ya no tiene texto de sesión abierta", () => {
    expect(Object.keys(es.session)).not.toContain("registered");
  });
});

describe("expiredResult: lo que hace expire", () => {
  it("deja la sesión sin email y anuncia que ha caducado", () => {
    expect(expiredResult()).toEqual({ session: { status: "anonymous" }, announcement: es.session.expired });
    expect(es.session.expired).toBe("La sesión ha caducado. Vuelve a entrar.");
  });

  it("tras caducar, una respuesta tardía de quién soy con sesión no devuelve el email", () => {
    const { session } = expiredResult();
    expect(sessionAfterWhoAmI(session, AUTHENTICATED)).toBe(session);
  });
});

describe("shouldLeaveAuthForm", () => {
  it("solo con sesión abierta se sale del formulario de registro o de entrada", () => {
    expect(shouldLeaveAuthForm("authenticated")).toBe(true);
    expect(shouldLeaveAuthForm("anonymous")).toBe(false);
    expect(shouldLeaveAuthForm("unknown")).toBe(false);
  });
});

describe("settleUnexpected", () => {
  const credentials = { email: "ana@example.com", password: "secreto-muy-largo" };

  it.each<LogoutOutcome | RegisterOutcome | LoginOutcome>([
    { kind: "loggedOut" },
    ...FAILURE_REASONS.map((reason) => ({ kind: "failed" as const, reason })),
    { kind: "pending" },
    { kind: "loggedIn", email: EMAIL, proposeDisplayName: false },
    { kind: "credentialsInvalid" },
    { kind: "accountInactive" },
    { kind: "throttled", retryAfterSeconds: 60 },
  ])("devuelve tal cual %o, con una sola llamada y sin registrar nada", async (outcome) => {
    const run = vi.fn(async () => outcome);
    const logError = vi.fn();

    await expect(settleUnexpected(run, logError)).resolves.toEqual(outcome);
    expect(run).toHaveBeenCalledTimes(1);
    expect(logError).not.toHaveBeenCalled();
  });

  it("un rechazo es un fallo del código: failed(unexpected), registrado una vez con ese error y sin lanzar", async () => {
    const failure = new RangeError("fallo del código");
    const logError = vi.fn();

    const outcome = await settleUnexpected(async () => {
      throw failure;
    }, logError);

    expect(outcome).toEqual({ kind: "failed", reason: "unexpected" });
    expect(logError).toHaveBeenCalledExactlyOnceWith(failure);
  });

  it("lo que se registra no incluye el email ni la contraseña que lleva la llamada", async () => {
    const logError = vi.fn();
    const send = vi.fn<(sent: typeof credentials) => Promise<LoginOutcome>>(async () => {
      throw new Error("boom");
    });

    await settleUnexpected(() => send(credentials), logError);

    expect(send).toHaveBeenCalledExactlyOnceWith(credentials);
    const logged = JSON.stringify(logError.mock.calls, (_key, value: unknown) =>
      value instanceof Error ? { name: value.name, message: value.message } : value,
    );
    expect(logged).not.toContain(credentials.password);
    expect(logged).not.toContain(credentials.email);
  });

  it("una llamada que lanza de forma síncrona también da failed(unexpected)", async () => {
    const logError = vi.fn();
    const run = vi.fn((): Promise<LoginOutcome> => {
      throw new TypeError("síncrono");
    });

    await expect(settleUnexpected(run, logError)).resolves.toEqual({ kind: "failed", reason: "unexpected" });
    expect(logError).toHaveBeenCalledTimes(1);
  });
});
