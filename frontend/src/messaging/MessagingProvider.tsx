import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useState, type ReactNode } from "react";

import type { MessagingClient } from "../api/messaging";
import type { WhoAmIResult } from "../api/session";
import { useSession } from "../session/SessionProvider";
import { settleUnexpected } from "../session/sessionState";
import { channelWanted, rejectionFollowUp, sessionAfterCheck } from "./channelLifecycle";
import { createNoticeBus, type BusEvent } from "./noticeBus";
import { createRealtimeClient, realtimeUrl, type RealtimeStatus } from "./realtimeClient";
import { createEchoFilter, createPacedRefresh } from "./refreshPolicy";
import { INITIAL_UNREAD, unreadReducer } from "./unread";

export type MessagingContextValue = {
  // null mientras no se sabe o si el contador falla: la campana no pinta número
  unreadCount: number | null;
  unreadAnnouncement: string;
  connection: RealtimeStatus;
  // Las pantallas piden de nuevo lo suyo cuando llega un aviso o se recupera el canal; el aviso nunca trae contenido
  subscribeNotices: (listener: (event: BusEvent) => void) => () => void;
  // Esta pestaña acaba de marcar como leída una conversación: el contador que devolvió la marca sustituye a una lectura y su aviso eco se ignora
  applyUnreadCount: (conversationId: string, unreadConversations: number) => void;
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
  const [echoes] = useState(() => createEchoFilter(Date.now));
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
    const reloadUnread = createPacedRefresh(async () => {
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
      onNotice: (notice) => {
        if (echoes.consume(notice)) return;
        reloadUnread.request();
        notices.publish({ kind: "notice", notice });
      },
      onStatus: setConnection,
      onRejected: (code) => {
        if (rejectionFollowUp(code) === "checkSession") checkSession();
      },
      onReconnected: () => {
        reloadUnread.request();
        notices.publish({ kind: "reconnected" });
      },
    });
    const onVisibility = () => realtime.visibilityChanged();
    const onOnline = () => realtime.networkOnline();
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("online", onOnline);

    realtime.start();
    reloadUnread.request();

    return () => {
      controller.abort();
      reloadUnread.cancel();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("online", onOnline);
      realtime.stop();
      dispatch({ type: "reset" });
    };
  }, [wanted, client, whoAmI, expire, logError, notices, echoes]);

  const applyUnreadCount = useCallback(
    (conversationId: string, unreadConversations: number) => {
      dispatch({ type: "loaded", count: unreadConversations });
      echoes.expect(conversationId, unreadConversations);
      notices.publish({ kind: "read", conversationId });
    },
    [echoes, notices],
  );

  const value = useMemo(
    () => ({
      unreadCount: unread.count,
      unreadAnnouncement: unread.announcement,
      connection,
      subscribeNotices: notices.subscribe,
      applyUnreadCount,
    }),
    [unread.count, unread.announcement, connection, notices, applyUnreadCount],
  );

  return <MessagingContext.Provider value={value}>{children}</MessagingContext.Provider>;
}

export function useMessaging(): MessagingContextValue {
  const value = useContext(MessagingContext);
  if (!value) throw new Error("useMessaging necesita un MessagingProvider");
  return value;
}
