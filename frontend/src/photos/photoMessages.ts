import { PHOTO_FAILURE_CODES, type PhotoFailureCode } from "../api/assetPhotos";
import { es } from "../i18n/es";
import type { PrepareFailureReason } from "./prepareProtocol";

// Qué puede hacer la persona ante cada causa
export type PhotoAction = "retry" | "wait" | "chooseAnother" | "signIn" | "check" | "none";

// Los códigos del servidor, los del cliente, los de la preparación y la respuesta perdida
export const PHOTO_MESSAGE_CODES = [...PHOTO_FAILURE_CODES, "unreadable", "cannotPrepare", "lost"] as const;
export type PhotoMessageCode = PhotoFailureCode | PrepareFailureReason | "lost";

export type PhotoMessage = { text: string; action: PhotoAction };

const ACTIONS: Record<PhotoMessageCode, PhotoAction> = {
  file_required: "chooseAnother",
  file_too_many: "retry",
  file_too_large: "chooseAnother",
  file_corrupt: "chooseAnother",
  file_format_unsupported: "chooseAnother",
  file_unprocessable: "chooseAnother",
  image_too_large: "chooseAnother",
  crop_required: "chooseAnother",
  crop_not_integer: "chooseAnother",
  crop_negative: "chooseAnother",
  crop_outside_image: "chooseAnother",
  crop_aspect_invalid: "chooseAnother",
  crop_too_small: "chooseAnother",
  field_repeated: "retry",
  field_unknown: "retry",
  asset_id_invalid: "none",
  photo_id_invalid: "none",
  photo_limit_reached: "none",
  service_busy: "retry",
  throttled: "wait",
  payload_too_large: "chooseAnother",
  not_authenticated: "signIn",
  csrf_failed: "signIn",
  forbidden: "none",
  not_found: "none",
  internal_error: "retry",
  network: "retry",
  timeout: "retry",
  invalid_response: "retry",
  unrecognized: "retry",
  unreadable: "chooseAnother",
  cannotPrepare: "none",
  lost: "check",
};

const SECONDS_LIMIT = 90;

// Hasta minuto y medio en segundos; más, en minutos redondeados hacia arriba
export function waitText(seconds: number): string {
  const { seconds: inSeconds, minutes: inMinutes } = es.photos.wait;
  return seconds <= SECONDS_LIMIT
    ? inSeconds.replace("{n}", String(seconds))
    : inMinutes.replace("{n}", String(Math.ceil(seconds / 60)));
}

function isKnown(code: string): code is PhotoMessageCode {
  return Object.hasOwn(ACTIONS, code);
}

// Solo el código y la espera entran: nada que pueda llevar el nombre del fichero
export function photoMessage(failure: { code: PhotoMessageCode; retryAfterSeconds?: number }): PhotoMessage {
  const code = isKnown(failure.code) ? failure.code : "unrecognized";
  if (code === "throttled") {
    const { retryAfterSeconds } = failure;
    const text =
      retryAfterSeconds === undefined
        ? es.photos.messages.throttledNoWait
        : es.photos.messages.throttled.replace("{wait}", waitText(retryAfterSeconds));
    return { text, action: ACTIONS.throttled };
  }
  return { text: es.photos.messages[code], action: ACTIONS[code] };
}
