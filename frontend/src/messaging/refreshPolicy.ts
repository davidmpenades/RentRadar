import type { RealtimeNotice } from "./realtimeClient";
import { createCoalescer } from "./unread";

// Con el tope de lecturas por minuto, una ráfaga de avisos no puede traducirse en una lectura por aviso
export const REFRESH_INTERVAL_MS = 3_000;
// El aviso de la marca propia llega en cuanto el servidor la guarda; pasado este tiempo ya no se espera
const ECHO_TTL_MS = 5_000;

type Clock<Handle> = {
  now: () => number;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
};

// La primera petición sale al momento; las que caen dentro del intervalo se funden en una sola, al cumplirse, para no perder el último estado
export function createPacer<Handle>(fire: () => void, intervalMs: number, clock: Clock<Handle>) {
  let lastFiredAt: number | null = null;
  let timer: { handle: Handle } | null = null;
  let cancelled = false;

  function fireNow() {
    lastFiredAt = clock.now();
    fire();
  }

  return {
    request(): void {
      if (cancelled || timer !== null) return;
      const wait = lastFiredAt === null ? 0 : lastFiredAt + intervalMs - clock.now();
      if (wait <= 0) {
        fireNow();
        return;
      }
      timer = {
        handle: clock.setTimer(() => {
          timer = null;
          fireNow();
        }, wait),
      };
    },
    cancel(): void {
      cancelled = true;
      if (timer) clock.clearTimer(timer.handle);
      timer = null;
    },
  };
}

// Un refresco por intervalo, y nunca dos a la vez: lo que llega con uno en curso espera a que acabe
export function createPacedRefresh(run: () => Promise<void>) {
  const refresh = createCoalescer(run);
  return createPacer(() => void refresh(), REFRESH_INTERVAL_MS, {
    now: Date.now,
    setTimer: (callback, ms) => setTimeout(callback, ms),
    clearTimer: (handle) => clearTimeout(handle),
  });
}

// El servidor avisa también a la pestaña que marcó como leído, con el contador que esa misma marca ya devolvió: ese aviso no trae nada nuevo
export function createEchoFilter(now: () => number, ttlMs: number = ECHO_TTL_MS) {
  const expected = new Map<string, { unreadConversations: number; at: number }>();
  return {
    expect(conversationId: string, unreadConversations: number): void {
      expected.set(conversationId, { unreadConversations, at: now() });
    },
    // Verdadero una sola vez por marca; otro contador u otra conversación es un aviso real
    consume(notice: RealtimeNotice): boolean {
      const entry = expected.get(notice.conversationId);
      if (!entry) return false;
      if (now() - entry.at > ttlMs) {
        expected.delete(notice.conversationId);
        return false;
      }
      if (entry.unreadConversations !== notice.unreadConversations) return false;
      expected.delete(notice.conversationId);
      return true;
    },
  };
}
