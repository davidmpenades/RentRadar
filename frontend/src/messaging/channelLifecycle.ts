import type { WhoAmIResult } from "../api/session";
import type { SessionStatus } from "../session/sessionState";
import type { RealtimeStatus } from "./realtimeClient";

// Un solo canal por pestaña, y solo con la sesión comprobada: sin ella o por comprobar, cerrado
export function channelWanted(status: SessionStatus): boolean {
  return status === "authenticated";
}

// 4400, 4401 y 4403 pueden deberse a la sesión; 4429 (demasiadas conexiones) no, y no se reintenta
export function rejectionFollowUp(code: number): "checkSession" | "none" {
  return code === 4400 || code === 4401 || code === 4403 ? "checkSession" : "none";
}

export function sessionAfterCheck(result: WhoAmIResult): "expire" | "keep" {
  return result.status === "anonymous" ? "expire" : "keep";
}

export function connectionNoticeVisible(status: RealtimeStatus): boolean {
  return status === "down";
}
