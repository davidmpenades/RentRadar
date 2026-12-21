import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { messagingClient } from "../api/messaging";
import { FROM_INBOX_STATE } from "../app/navigation";
import { conversationIdOf } from "../app/route";
import { es } from "../i18n/es";
import { ConversationPane } from "../messaging/ConversationPane";
import { INITIAL_INBOX, inboxReducer, inboxView } from "../messaging/inboxState";
import { InboxView } from "../messaging/InboxView";
import { inboxWanted, messagingAccess, messagingLayout } from "../messaging/messagingAccess";
import { useMessaging } from "../messaging/MessagingProvider";
import { createPacedRefresh } from "../messaging/refreshPolicy";
import { useSession } from "../session/SessionProvider";
import { settleUnexpected } from "../session/sessionState";
import { useWideLayout } from "../ui/useWideLayout";

type MessagesPageProps = {
  route: "messages" | "conversation";
  path: string;
  onLeaveToLogin: (from: string) => void;
  onCloseConversation: () => void;
  onNavigate: (path: string, state?: unknown) => void;
};

// La bandeja vive mientras la página está montada, también al pasar a una conversación: Volver no la recarga de cero
function useInbox(enabled: boolean, expire: () => void) {
  const { subscribeNotices } = useMessaging();
  const [state, dispatch] = useReducer(inboxReducer, INITIAL_INBOX);
  const [now, setNow] = useState(() => new Date());
  const [attempt, setAttempt] = useState(0);
  const controllerRef = useRef<AbortController | null>(null);
  const moreInFlight = useRef(false);
  const focusIndex = useRef<number | null>(null);
  const listRef = useRef<HTMLUListElement>(null);

  useEffect(() => {
    if (!enabled) return;
    // Al salir de la página o al reintentar, lo que aún vuele no se aplica
    const controller = new AbortController();
    const { signal } = controller;
    controllerRef.current = controller;
    const report = (error: unknown) => {
      if (!signal.aborted) console.error(error);
    };

    // Cada aviso es una pista: la lista se vuelve a pedir y nunca se pinta lo que trae el aviso
    const reloadFirstPage = createPacedRefresh(async () => {
      const result = inboxView(await settleUnexpected(() => messagingClient.listConversations({}, signal), report));
      if (signal.aborted) return;
      if (result.kind === "expired") expire();
      else if (result.kind === "page") {
        setNow(new Date());
        dispatch({ type: "firstPage", page: result.page });
      } else dispatch({ type: "firstPageFailed", failure: result.failure });
    });
    const unsubscribe = subscribeNotices((event) => {
      if (event.kind === "read") dispatch({ type: "read", conversationId: event.conversationId });
      else reloadFirstPage.request();
    });
    reloadFirstPage.request();

    return () => {
      controller.abort();
      reloadFirstPage.cancel();
      unsubscribe();
      controllerRef.current = null;
    };
  }, [enabled, attempt, expire, subscribeNotices]);

  // Si «Cargar más» desaparece con el foco encima, el foco pasa a la primera conversación nueva
  useEffect(() => {
    const index = focusIndex.current;
    focusIndex.current = null;
    if (index === null || document.activeElement !== document.body) return;
    listRef.current?.querySelectorAll("a")[index]?.focus();
  }, [state.items]);

  const retry = useCallback(() => {
    dispatch({ type: "retry" });
    setAttempt((current) => current + 1);
  }, []);

  const loadMore = useCallback(() => {
    const controller = controllerRef.current;
    const cursor = state.nextCursor;
    if (!controller || cursor === null || moreInFlight.current) return;
    const { signal } = controller;
    const alreadyShown = state.items.length;
    moreInFlight.current = true;
    dispatch({ type: "moreStarted" });
    const report = (error: unknown) => {
      if (!signal.aborted) console.error(error);
    };
    void settleUnexpected(() => messagingClient.listConversations({ cursor }, signal), report).then((outcome) => {
      moreInFlight.current = false;
      if (signal.aborted) return;
      const result = inboxView(outcome);
      if (result.kind === "expired") expire();
      else if (result.kind === "page") {
        if (result.page.next_cursor === null) focusIndex.current = alreadyShown;
        dispatch({ type: "morePage", page: result.page });
      } else dispatch({ type: "moreFailed", failure: result.failure });
    });
  }, [state.nextCursor, state.items.length, expire]);

  return { state, now, listRef, retry, loadMore };
}

export function MessagesPage({ route, path, onLeaveToLogin, onCloseConversation, onNavigate }: MessagesPageProps) {
  const { status, expire } = useSession();
  const access = messagingAccess(status);
  const wide = useWideLayout() === "wide";
  const layout = messagingLayout(route, wide);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const { state, now, listRef, retry, loadMore } = useInbox(inboxWanted(access, layout), expire);

  // Sin sesión se va a entrar sin dejar la mensajería en el historial
  useEffect(() => {
    if (access === "leave") onLeaveToLogin(path);
  }, [access, path, onLeaveToLogin]);

  // El shell enfoca la zona después de los efectos de la página: el foco al título se aplaza un microtask
  const focusHeading = access === "show" && layout.inbox && route === "messages";
  useEffect(() => {
    if (!focusHeading) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) headingRef.current?.focus();
    });
    return () => {
      cancelled = true;
    };
  }, [focusHeading]);

  const retryAndFocus = useCallback(() => {
    retry();
    headingRef.current?.focus();
  }, [retry]);

  if (access !== "show") return null;

  const conversationId = route === "conversation" ? conversationIdOf(path) : null;
  // La marca de la bandeja permite que Volver retroceda sin añadir entradas al historial
  const openFromInbox = (to: string) => onNavigate(to, FROM_INBOX_STATE);
  const Column = wide ? "aside" : "div";
  return (
    <main className="flex h-full min-h-0">
      {layout.inbox && (
        <Column
          className={`relative h-full overflow-y-auto bg-surface ${wide ? "w-[340px] shrink-0 border-r border-line" : "w-full"}`}
        >
          <InboxView
            state={state}
            now={now}
            currentId={conversationId}
            onRetry={retryAndFocus}
            onLoadMore={loadMore}
            onNavigate={openFromInbox}
            headingRef={headingRef}
            listRef={listRef}
          />
        </Column>
      )}
      {layout.pane === "chooser" && (
        <div className="flex min-w-0 flex-1 items-center justify-center p-6 text-center">
          <p className="text-lg text-muted">{es.messaging.inbox.pick}</p>
        </div>
      )}
      {layout.pane === "conversation" && conversationId !== null && (
        <ConversationPane
          conversationId={conversationId}
          onBack={wide ? null : onCloseConversation}
          expire={expire}
        />
      )}
    </main>
  );
}
