import type { OpenOutcome } from "../api/messaging";
import { es } from "../i18n/es";
import type { SessionStatus } from "../session/sessionState";

export type ContactAction = "ignore" | "login" | "open";

// Con la sesión por comprobar, o ya enviando, pulsar no hace nada: ni entrar ni una segunda petición
export function contactAction(status: SessionStatus, sending: boolean): ContactAction {
  if (sending || status === "unknown") return "ignore";
  return status === "anonymous" ? "login" : "open";
}

export type ContactError =
  | { kind: "own" }
  | { kind: "unavailable" }
  | { kind: "throttled"; seconds: number }
  | { kind: "network" }
  | { kind: "timeout" }
  | { kind: "server" }
  | { kind: "other" };

export type ContactState = { sending: boolean; error: ContactError | null };

export const INITIAL_CONTACT: ContactState = { sending: false, error: null };

export type ContactEvent = { type: "started" } | { type: "failed"; error: ContactError } | { type: "settled" };

export function contactReducer(_state: ContactState, event: ContactEvent): ContactState {
  switch (event.type) {
    // Vaciar el error al empezar hace que un segundo fallo igual vuelva a anunciarse
    case "started":
      return { sending: true, error: null };
    case "failed":
      return { sending: false, error: event.error };
    case "settled":
      return INITIAL_CONTACT;
  }
}

export type ContactResult =
  | { kind: "go"; conversationId: string }
  | { kind: "expired" }
  | { kind: "error"; error: ContactError };

type SettledOpen = OpenOutcome | { kind: "failed"; reason: "unexpected" };

const failure = (error: ContactError): ContactResult => ({ kind: "error", error });

// Traduce lo que respondió el servidor a lo que hace la ficha
export function contactOutcome(outcome: SettledOpen): ContactResult {
  switch (outcome.kind) {
    case "created":
    case "reopened":
      return { kind: "go", conversationId: outcome.conversation.id };
    case "expired":
      return { kind: "expired" };
    case "notFound":
      return failure({ kind: "unavailable" });
    case "throttled":
      return failure({ kind: "throttled", seconds: outcome.retryAfterSeconds });
    case "rejected":
      return failure(outcome.codes.includes("asset_is_own") ? { kind: "own" } : { kind: "other" });
    case "failed":
      if (outcome.reason === "network" || outcome.reason === "timeout" || outcome.reason === "server") {
        return failure({ kind: outcome.reason });
      }
      return failure({ kind: "other" });
  }
}

const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;

// Siempre hacia arriba: esperar menos de lo dicho volvería a dar el mismo rechazo
function waitText(seconds: number): string {
  const { minute, minutes, hour, hours } = es.detail.contact.wait;
  if (seconds > SECONDS_PER_HOUR) {
    return hours.replace("{count}", String(Math.ceil(seconds / SECONDS_PER_HOUR)));
  }
  if (seconds === SECONDS_PER_HOUR) return hour;
  const count = Math.max(1, Math.ceil(seconds / SECONDS_PER_MINUTE));
  return count === 1 ? minute : minutes.replace("{count}", String(count));
}

export function contactErrorText(error: ContactError): string {
  switch (error.kind) {
    case "own":
      return es.detail.contact.errors.own;
    case "unavailable":
      return es.detail.contact.errors.unavailable;
    case "throttled":
      return es.detail.contact.errors.throttled.replace("{wait}", waitText(error.seconds));
    case "network":
    case "timeout":
    case "server":
      return es.detail.errors[error.kind];
    case "other":
      return es.detail.errors.unexpected;
  }
}

// Con el bien propio, no disponible o el límite agotado, volver a pedirlo daría lo mismo
export function canRetryContact(error: ContactError): boolean {
  return error.kind !== "own" && error.kind !== "unavailable" && error.kind !== "throttled";
}

export type ContactPresentation = { ariaDisabled: boolean; message: string; canRetry: boolean };

export function contactPresentation(status: SessionStatus, state: ContactState): ContactPresentation {
  return {
    ariaDisabled: contactAction(status, state.sending) === "ignore",
    message: state.error ? contactErrorText(state.error) : "",
    canRetry: state.error ? canRetryContact(state.error) : false,
  };
}
