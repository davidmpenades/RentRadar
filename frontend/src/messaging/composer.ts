import type { Message, SendOutcome } from "../api/messaging";

export type ComposerError =
  | "empty"
  | "throttled"
  | "text_invisible"
  | "text_too_long"
  | "text_forbidden_character"
  | "network"
  | "timeout"
  | "server"
  | "expired"
  | "notFound"
  | "other";

export type ComposerState = {
  text: string;
  // Identifica el intento de este texto: se reutiliza al reintentar y cambia si se edita
  clientId: string | null;
  sending: boolean;
  error: ComposerError | null;
};

export const INITIAL_COMPOSER: ComposerState = { text: "", clientId: null, sending: false, error: null };

export type ComposerEvent =
  | { type: "edit"; text: string }
  | { type: "emptySubmitted" }
  | { type: "started"; clientId: string }
  | { type: "failed"; error: ComposerError }
  | { type: "succeeded" };

export function composerReducer(state: ComposerState, event: ComposerEvent): ComposerState {
  switch (event.type) {
    case "edit":
      // Mientras se envía, el texto es el del intento en curso
      if (state.sending) return state;
      return { ...state, text: event.text, clientId: event.text === state.text ? state.clientId : null, error: null };
    case "emptySubmitted":
      return { ...state, error: "empty" };
    case "started":
      return { ...state, clientId: event.clientId, sending: true, error: null };
    case "failed":
      return { ...state, sending: false, error: event.error };
    case "succeeded":
      return INITIAL_COMPOSER;
  }
}

// El servidor decide qué es un texto válido; aquí solo se evita enviar uno vacío
export function isSendable(text: string): boolean {
  return text.trim() !== "";
}

export type SendDecision = { kind: "send"; clientId: string; text: string } | { kind: "empty" } | { kind: "ignore" };

// El id nuevo entra como parámetro: un doble clic o un reintento no generan otro mensaje
export function prepareSend(state: ComposerState, newClientId: string): SendDecision {
  if (state.sending) return { kind: "ignore" };
  if (!isSendable(state.text)) return { kind: "empty" };
  return { kind: "send", clientId: state.clientId ?? newClientId, text: state.text };
}

export type KeyAction = "send" | "newline" | "none";

// Intro envía; Mayús+Intro deja el salto de línea; durante una composición IME, Intro confirma la palabra
export function composerKeyAction({
  key,
  shiftKey,
  isComposing,
}: {
  key: string;
  shiftKey: boolean;
  isComposing: boolean;
}): KeyAction {
  if (key !== "Enter" || isComposing) return "none";
  return shiftKey ? "newline" : "send";
}

type SettledSend = SendOutcome | { kind: "failed"; reason: "unexpected" };

export type SendResult = { kind: "sent"; message: Message } | { kind: "failed"; error: ComposerError };

const TEXT_REJECTIONS = ["text_invisible", "text_too_long", "text_forbidden_character"] as const;

// Traduce lo que respondió el servidor al error que se enseña bajo el redactor
export function composerFailure(outcome: SettledSend): SendResult {
  switch (outcome.kind) {
    case "created":
    case "duplicate":
      return { kind: "sent", message: outcome.message };
    case "throttled":
      return { kind: "failed", error: "throttled" };
    case "expired":
      return { kind: "failed", error: "expired" };
    case "notFound":
      return { kind: "failed", error: "notFound" };
    case "rejected": {
      const reason = TEXT_REJECTIONS.find((code) => outcome.codes.includes(code));
      return { kind: "failed", error: reason ?? "other" };
    }
    case "failed":
      if (outcome.reason === "network" || outcome.reason === "timeout" || outcome.reason === "server") {
        return { kind: "failed", error: outcome.reason };
      }
      return { kind: "failed", error: "other" };
  }
}
