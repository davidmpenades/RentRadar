import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { messagingClient } from "../api/messaging";
import { settleUnexpected } from "../session/sessionState";
import { composerFailure, type SendResult } from "./composer";
import {
  conversationFailure,
  conversationLoadResult,
  conversationReducer,
  createReadMarker,
  INITIAL_CONVERSATION,
  MESSAGE_PAGE_SIZE,
} from "./conversationState";
import { useMessaging } from "./MessagingProvider";
import { createPacedRefresh } from "./refreshPolicy";

// Una conversación abierta: se carga, se refresca cuando llega un aviso y marca lo leído. Se monta con la clave de su id
export function useConversation(conversationId: string, expire: () => void) {
  const { subscribeNotices, applyUnreadCount } = useMessaging();
  const [state, dispatch] = useReducer(conversationReducer, INITIAL_CONVERSATION);
  const [now, setNow] = useState(() => new Date());
  const [attempt, setAttempt] = useState(0);
  const controllerRef = useRef<AbortController | null>(null);
  const olderInFlight = useRef(false);
  const markerRef = useRef<((upTo: string) => void) | null>(null);

  useEffect(() => {
    // Al salir o al reintentar, lo que aún vuele no se aplica
    const controller = new AbortController();
    const { signal } = controller;
    controllerRef.current = controller;
    const report = (error: unknown) => {
      if (!signal.aborted) console.error(error);
    };

    async function load(): Promise<boolean> {
      const [conversation, page] = await Promise.all([
        settleUnexpected(() => messagingClient.getConversation(conversationId, signal), report),
        settleUnexpected(() => messagingClient.listMessages(conversationId, { limit: MESSAGE_PAGE_SIZE }, signal), report),
      ]);
      if (signal.aborted) return false;
      const result = conversationLoadResult(conversation, page);
      if (result.kind === "expired") expire();
      else if (result.kind === "notFound") dispatch({ type: "notFound" });
      else if (result.kind === "error") dispatch({ type: "failed", failure: result.failure });
      else {
        setNow(new Date());
        dispatch({ type: "loaded", conversation: result.conversation, page: result.page });
      }
      return result.kind === "loaded";
    }
    const loaded = load();

    // Cada aviso es una pista: se vuelve a pedir la última página y nunca se pinta lo que trae el aviso
    const refresh = createPacedRefresh(async () => {
      if (!(await loaded)) return;
      const outcome = await settleUnexpected(
        () => messagingClient.listMessages(conversationId, { limit: MESSAGE_PAGE_SIZE }, signal),
        report,
      );
      if (signal.aborted) return;
      if (outcome.kind === "expired") expire();
      // Un refresco fallido no se ve: el siguiente aviso lo repite
      else if (outcome.kind === "loaded") {
        setNow(new Date());
        dispatch({ type: "refreshed", page: outcome.page });
      }
    });
    const unsubscribe = subscribeNotices((event) => {
      if (event.kind !== "read") refresh.request();
    });

    // Un fallo no se ve ni se repite solo: el siguiente cambio de la conversación vuelve a intentarlo
    markerRef.current = createReadMarker(async (upTo) => {
      const outcome = await settleUnexpected(() => messagingClient.markConversationRead(conversationId, upTo, signal), report);
      if (signal.aborted) return false;
      if (outcome.kind === "expired") expire();
      if (outcome.kind !== "marked") return false;
      dispatch({ type: "marked", upTo });
      applyUnreadCount(conversationId, outcome.unreadConversations);
      return true;
    });

    return () => {
      controller.abort();
      refresh.cancel();
      unsubscribe();
      controllerRef.current = null;
      markerRef.current = null;
      olderInFlight.current = false;
    };
  }, [conversationId, attempt, expire, subscribeNotices, applyUnreadCount]);

  const retry = useCallback(() => {
    dispatch({ type: "retry" });
    setAttempt((current) => current + 1);
  }, []);

  const firstId = state.messages[0]?.id;
  const loadOlder = useCallback(() => {
    const controller = controllerRef.current;
    if (!controller || firstId === undefined || olderInFlight.current) return;
    const { signal } = controller;
    olderInFlight.current = true;
    dispatch({ type: "olderStarted" });
    const report = (error: unknown) => {
      if (!signal.aborted) console.error(error);
    };
    void settleUnexpected(
      () => messagingClient.listMessages(conversationId, { before: firstId, limit: MESSAGE_PAGE_SIZE }, signal),
      report,
    ).then((outcome) => {
      olderInFlight.current = false;
      if (signal.aborted) return;
      if (outcome.kind === "loaded") dispatch({ type: "olderLoaded", page: outcome.page });
      else if (outcome.kind === "expired") expire();
      else dispatch({ type: "olderFailed", failure: outcome.kind === "notFound" ? "unexpected" : conversationFailure(outcome) });
    });
  }, [conversationId, firstId, expire]);

  // Un envío no se aborta al salir: el mensaje puede haberse guardado ya y el reintento usa el mismo id
  const send = useCallback(
    async (attemptToSend: { clientId: string; text: string }): Promise<SendResult> => {
      const outcome = await settleUnexpected(
        () => messagingClient.sendMessage(conversationId, attemptToSend),
        (error) => console.error(error),
      );
      if (outcome.kind === "expired") expire();
      const result = composerFailure(outcome);
      if (result.kind === "sent") {
        setNow(new Date());
        dispatch({ type: "sent", message: result.message });
      }
      return result;
    },
    [conversationId, expire],
  );

  const markRead = useCallback((upTo: string) => markerRef.current?.(upTo), []);

  return { state, now, retry, loadOlder, send, markRead };
}
