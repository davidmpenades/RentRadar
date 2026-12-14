import { es } from "../i18n/es";

// Con diez o más el número no cabe en la insignia; el nombre accesible sí lleva la cifra real
const BADGE_CEILING = 9;

export function bellBadge(count: number | null): string | null {
  if (count === null || count === 0) return null;
  return count > BADGE_CEILING ? `${BADGE_CEILING}+` : String(count);
}

export function bellLabel(count: number | null): string {
  if (count === null || count === 0) return es.topBar.messages;
  if (count === 1) return es.topBar.messagesUnreadOne;
  return es.topBar.messagesUnreadMany.replace("{count}", String(count));
}

// Vacío en la primera carga, si no cambia y si el contador falla: solo se anuncia un cambio real
export function bellAnnouncement(previous: number | null, next: number | null): string {
  if (previous === null || next === null || previous === next) return "";
  if (next === 0) return es.topBar.messagesAnnounceNone;
  if (next === 1) return es.topBar.messagesAnnounceOne;
  return es.topBar.messagesAnnounceMany.replace("{count}", String(next));
}

export type UnreadState = { count: number | null; announcement: string };

export type UnreadEvent = { type: "loaded"; count: number } | { type: "failed" } | { type: "reset" };

export const INITIAL_UNREAD: UnreadState = { count: null, announcement: "" };

export function unreadReducer(state: UnreadState, event: UnreadEvent): UnreadState {
  if (event.type === "loaded") {
    return { count: event.count, announcement: bellAnnouncement(state.count, event.count) };
  }
  // Tras un fallo o al cerrarse la sesión no hay número, y la carga que siga cuenta como una primera
  return INITIAL_UNREAD;
}

// Como mucho una ejecución en curso y una pendiente: las peticiones que llegan mientras tanto se funden en una
export function createCoalescer(run: () => Promise<void>): () => Promise<void> {
  let loop: Promise<void> | null = null;
  let pending = false;

  async function drain() {
    try {
      do {
        pending = false;
        await run();
      } while (pending);
    } finally {
      loop = null;
    }
  }

  return () => {
    if (loop) {
      pending = true;
      return loop;
    }
    loop = drain();
    return loop;
  };
}
