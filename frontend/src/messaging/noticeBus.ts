import type { RealtimeNotice } from "./realtimeClient";

// Lo que se reparte nunca es contenido: el aviso lleva la conversación y el contador, y cada pantalla vuelve a pedir lo suyo por REST
export type BusEvent =
  | { kind: "notice"; notice: RealtimeNotice }
  // El canal se recupera sin un aviso concreto: todo puede haber cambiado
  | { kind: "reconnected" }
  // Esta pestaña acaba de marcar la conversación como leída: la bandeja lo refleja sin pedir nada
  | { kind: "read"; conversationId: string };

export function createNoticeBus() {
  const listeners = new Set<(event: BusEvent) => void>();
  return {
    subscribe(listener: (event: BusEvent) => void): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    publish(event: BusEvent): void {
      for (const listener of listeners) listener(event);
    },
  };
}
