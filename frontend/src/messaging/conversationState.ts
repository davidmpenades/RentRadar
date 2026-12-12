import { es } from "../i18n/es";

// El estado del bien se dice en texto y según el papel: «paused» solo existe para el propietario y «unavailable» para el interesado
export function assetStatusLabel(availability: "active" | "paused" | "available" | "unavailable"): string | null {
  if (availability === "paused") return es.messaging.assetStatus.paused;
  if (availability === "unavailable") return es.messaging.assetStatus.unavailable;
  return null;
}
