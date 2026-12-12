import type { SessionStatus } from "../session/sessionState";

export type MessagingAccess = "wait" | "leave" | "show";

// Con la sesión por comprobar ni se sale ni se pide nada: una carga directa no debe rebotar
export function messagingAccess(status: SessionStatus): MessagingAccess {
  if (status === "unknown") return "wait";
  return status === "authenticated" ? "show" : "leave";
}

export type MessagingLayout = {
  inbox: boolean;
  // none: la bandeja ocupa toda la pantalla; chooser: texto para elegir; conversation: la conversación
  pane: "none" | "chooser" | "conversation";
};

// Una sola vista por debajo de 900 px; desde 900 px, la bandeja siempre y a su derecha la conversación
export function messagingLayout(route: "messages" | "conversation", wide: boolean): MessagingLayout {
  if (!wide) return route === "messages" ? { inbox: true, pane: "none" } : { inbox: false, pane: "conversation" };
  return { inbox: true, pane: route === "messages" ? "chooser" : "conversation" };
}
