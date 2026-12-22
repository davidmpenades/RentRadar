import type { CreateFailure, CreateFailureCode } from "../api/createAsset";
import { es } from "../i18n/es";
import { waitText } from "../photos/photoMessages";

export const FORM_FIELDS = ["category", "title", "description", "price", "price_unit", "privacy_radius", "location"] as const;
export type FieldName = (typeof FORM_FIELDS)[number];
export type FieldErrors = Partial<Record<FieldName, string>>;

const isField = (name: string): name is FieldName => (FORM_FIELDS as readonly string[]).includes(name);

function fieldMessage(field: FieldName, code: string): string {
  const messages: Record<string, string> = es.newAsset.errors[field];
  return Object.hasOwn(messages, code) ? messages[code]! : es.newAsset.errors.generic;
}

// Lo que no es de un campo del formulario va a un aviso general: el código nunca se enseña
export function formErrors(fields: Record<string, string[]>): { errors: FieldErrors; general: string | null } {
  const errors: FieldErrors = {};
  let general: string | null = null;
  for (const [field, codes] of Object.entries(fields)) {
    if (isField(field)) errors[field] = fieldMessage(field, codes[0] ?? "");
    else general = es.newAsset.errors.generic;
  }
  return { errors, general };
}

export type FailureAction = "retry" | "signIn" | "none";

// Las causas propias del alta; las demás del cliente de fotos no pueden darse aquí
type ShownCode = keyof typeof es.newAsset.failures;

const ACTIONS: Record<ShownCode, FailureAction> = {
  network: "retry",
  timeout: "retry",
  service_busy: "retry",
  throttled: "retry",
  internal_error: "retry",
  invalid_response: "retry",
  unrecognized: "retry",
  payload_too_large: "none",
  forbidden: "none",
  asset_limit_reached: "none",
  not_authenticated: "signIn",
  csrf_failed: "signIn",
};

const isShown = (code: CreateFailureCode): code is CreateFailureCode & ShownCode => Object.hasOwn(ACTIONS, code);

export function failureMessage(failure: CreateFailure): { text: string; action: FailureAction } {
  const code: ShownCode = isShown(failure.code) ? failure.code : "unrecognized";
  const text = es.newAsset.failures[code];
  return {
    text: code === "throttled" ? text.replace("{wait}", waitText(failure.retryAfterSeconds ?? 0)) : text,
    action: ACTIONS[code],
  };
}
