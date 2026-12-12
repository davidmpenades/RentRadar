import { createContext, useContext, useEffect, useMemo, useReducer, useState, type ReactNode } from "react";

import type { MessagingClient } from "../api/messaging";
import type { WhoAmIResult } from "../api/session";
import { useSession } from "../session/SessionProvider";
import { settleUnexpected } from "../session/sessionState";
import { channelWanted, rejectionFollowUp, sessionAfterCheck } from "./channelLifecycle";
import { createNoticeBus } from "./noticeBus";
import { createRealtimeClient, realtimeUrl, type RealtimeStatus } from "./realtimeClient";
import { createCoalescer, INITIAL_UNREAD, unreadReducer } from "./unread";

export type MessagingContextValue = {
  // null mientras no se sabe o si el contador falla: la campana no pinta número
  unreadCount: number | null;
  unreadAnnouncement: string;
  connection: RealtimeStatus;
  // Las pantallas piden de nuevo lo suyo cuando llega un aviso o se recupera el canal; el aviso no trae datos
  subscribeNotices: (listener: () => void) => () => void;
};

const MessagingContext = createContext<MessagingContextValue | null>(null);

type MessagingProviderProps = {
  client: Pick<MessagingClient, "getUnreadCount">;
  whoAmI: (signal?: AbortSignal) => Promise<WhoAmIResult>;
  logError: (error: unknown) => void;
  children: ReactNode;
};

// Bajo SessionProvider: con la sesión abierta hay un solo canal por pestaña y el contador se pide por REST
export function MessagingProvider({ client, whoAmI, logError, children }: MessagingProviderProps) {
  const { status, expire } = useSession();
  const [unread, dispatch] = useReducer(unreadReducer, INITIAL_UNREAD);
  const [connection, setConnection] = useState<RealtimeStatus>("off");
  const [notices] = useState(createNoticeBus);
  const wanted = channelWanted(status);

  useEffect(() => {
    if (!wanted) return;
    // Al cerrarse el canal o la sesión, lo que aún vuele no se aplica
    const controller = new AbortController();
    const { signal } = controller;
    // Una petición cancelada al cerrar no es un fallo que registrar
    const report = (error: unknown) => {
      if (!signal.aborted) logError(error);
    };

    // Cada aviso es una pista: el número sale siempre de la petición, nunca del aviso
    const reloadUnread = createCoalescer(async () => {
      const outcome = await settleUnexpected(() => client.getUnreadCount(signal), report);
      if (signal.aborted) return;
      if (outcome.kind === "loaded") dispatch({ type: "loaded", count: outcome.unreadConversations });
      else dispatch({ type: "failed" });
      if (outcome.kind === "expired") expire();
    });

    function checkSession() {
      void settleUnexpected(() => whoAmI(signal), report).then((result) => {
        if (signal.aborted || !("status" in result)) return;
        if (sessionAfterCheck(result) === "expire") expire();
      });
    }

    const realtime = createRealtimeClient({
      url: realtimeUrl(window.location),
      createSocket: (url) => new WebSocket(url),
      setTimer: (callback, ms) => window.setTimeout(callback, ms),
      clearTimer: (handle) => window.clearTimeout(handle),
      random: Math.random,
      isHidden: () => document.hidden,
      isOnline: () => navigator.onLine,
      onNotice: () => {
        void reloadUnread();
        notices.publish();
      },
      onStatus: setConnection,
      onRejected: (code) => {
        if (rejectionFollowUp(code) === "checkSession") checkSession();
      },
      onReconnected: () => {
        void reloadUnread();
        notices.publish();
      },
    });
    const onVisibility = () => realtime.visibilityChanged();
    const onOnline = () => realtime.networkOnline();
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("online", onOnline);

    realtime.start();
    void reloadUnread();

    return () => {
      controller.abort();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("online", onOnline);
      realtime.stop();
      dispatch({ type: "reset" });
    };
  }, [wanted, client, whoAmI, expire, logError, notices]);

  const value = useMemo(
    () => ({
      unreadCount: unread.count,
      unreadAnnouncement: unread.announcement,
      connection,
      subscribeNotices: notices.subscribe,
    }),
    [unread.count, unread.announcement, connection, notices],
  );

  return <MessagingContext.Provider value={value}>{children}</MessagingContext.Provider>;
}

export function useMessaging(): MessagingContextValue {
  const value = useContext(MessagingContext);
  if (!value) throw new Error("useMessaging necesita un MessagingProvider");
  return value;
}
