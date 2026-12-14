import type { DisplayNameRejection, FailureReason } from "../api/profile";
import { es } from "../i18n/es";
import { waitMinutes } from "../i18n/format";

export type DisplayNamePhase = "idle" | "saving" | "saved" | "removed" | "rejected" | "throttled" | "failed";

export type DisplayNameState = {
  load: "loading" | "ready" | "failed";
  loadFailure: FailureReason | null;
  text: string;
  phase: DisplayNamePhase;
  code: DisplayNameRejection | null;
  retryAfterSeconds: number | null;
  failure: FailureReason | null;
};

export type DisplayNameEvent =
  | { kind: "loadStarted" }
  | { kind: "loaded"; displayName: string }
  | { kind: "loadFailed"; reason: FailureReason }
  | { kind: "edited"; text: string }
  | { kind: "saveStarted" }
  | { kind: "saved"; displayName: string }
  | { kind: "rejected"; code: DisplayNameRejection }
  | { kind: "throttled"; retryAfterSeconds: number }
  | { kind: "saveFailed"; reason: FailureReason };

export const INITIAL_DISPLAY_NAME: DisplayNameState = {
  load: "loading",
  loadFailure: null,
  text: "",
  phase: "idle",
  code: null,
  retryAfterSeconds: null,
  failure: null,
};

const WITHOUT_RESULT = { code: null, retryAfterSeconds: null, failure: null } as const;

export function displayNameReducer(state: DisplayNameState, event: DisplayNameEvent): DisplayNameState {
  switch (event.kind) {
    case "loadStarted":
      return INITIAL_DISPLAY_NAME;
    case "loaded":
      return { ...INITIAL_DISPLAY_NAME, load: "ready", text: event.displayName };
    case "loadFailed":
      return { ...INITIAL_DISPLAY_NAME, load: "failed", loadFailure: event.reason };
    case "edited":
      // Mientras guarda, el campo no cambia: el valor del servidor lo sustituye al terminar
      if (state.load !== "ready" || state.phase === "saving") return state;
      return { ...state, ...WITHOUT_RESULT, text: event.text, phase: "idle" };
    case "saveStarted":
      if (state.load !== "ready" || state.phase === "saving") return state;
      return { ...state, ...WITHOUT_RESULT, phase: "saving" };
    case "saved":
      // El valor normalizado es el del servidor, nunca un recorte hecho aquí
      return { ...state, ...WITHOUT_RESULT, text: event.displayName, phase: event.displayName === "" ? "removed" : "saved" };
    case "rejected":
      return { ...state, ...WITHOUT_RESULT, phase: "rejected", code: event.code };
    case "throttled":
      return { ...state, ...WITHOUT_RESULT, phase: "throttled", retryAfterSeconds: event.retryAfterSeconds };
    case "saveFailed":
      return { ...state, ...WITHOUT_RESULT, phase: "failed", failure: event.reason };
  }
}

function failureText(reason: FailureReason): string {
  // Un 413 solo llega con un texto desmedido: dice lo mismo que el límite de longitud
  if (reason === "tooLarge") return es.profile.displayName.rejections.too_long;
  return es.profile.displayName.failures[reason];
}

// Lo que la región de estado anuncia en cada momento
export function displayNameStatusText(state: DisplayNameState): string {
  const text = es.profile.displayName;
  if (state.load === "loading") return text.loading;
  if (state.load === "failed") return state.loadFailure === null ? "" : failureText(state.loadFailure);
  switch (state.phase) {
    case "idle":
      return "";
    case "saving":
      return text.saving;
    case "saved":
      return text.saved;
    case "removed":
      return text.removed;
    case "rejected":
      return state.code === null ? "" : text.rejections[state.code];
    case "throttled":
      return state.retryAfterSeconds === null
        ? ""
        : text.throttled.replace("{minutes}", String(waitMinutes(state.retryAfterSeconds)));
    case "failed":
      return state.failure === null ? "" : failureText(state.failure);
  }
}

// Un rechazo o un texto desmedido marcan el campo; un fallo de red no es culpa del texto
export function isDisplayNameInvalid(state: DisplayNameState): boolean {
  return state.phase === "rejected" || (state.phase === "failed" && state.failure === "tooLarge");
}

// Rojo para lo que sale mal; el resto, en tono apagado
export function isDisplayNameProblem(state: DisplayNameState): boolean {
  if (state.load === "failed") return true;
  return state.phase === "rejected" || state.phase === "throttled" || state.phase === "failed";
}
