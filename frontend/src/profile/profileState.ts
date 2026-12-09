import type { SessionStatus } from "../session/sessionState";

export type ProfileAccess = "wait" | "leave" | "show";

// Con la sesión por comprobar ni se sale ni se pide nada: una carga directa no debe rebotar
export function profileAccess(status: SessionStatus): ProfileAccess {
  if (status === "unknown") return "wait";
  return status === "authenticated" ? "show" : "leave";
}
