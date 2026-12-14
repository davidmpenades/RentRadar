import { useEffect, useRef } from "react";

import { isConversationId } from "../app/route";
import type { SendResult } from "./composer";
import { ConversationView } from "./ConversationView";
import { INITIAL_CONVERSATION, type ConversationState } from "./conversationState";
import { useConversation } from "./useConversation";

type ConversationPaneProps = {
  conversationId: string;
  onBack: (() => void) | null;
  expire: () => void;
};

const NOT_FOUND: ConversationState = { ...INITIAL_CONVERSATION, status: "notFound" };
// Sin conversación no se pinta historial ni redactor: estas funciones no se llaman
const EPOCH = new Date(0);
const NEVER = () => {};
const NEVER_SENDS = () => Promise.resolve<SendResult>({ kind: "failed", error: "notFound" });

// El foco va al título de la zona al abrir; se aplaza un microtask porque el shell enfoca su zona después de los efectos de la página
function useFocusOnOpen() {
  const headingRef = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) headingRef.current?.focus();
    });
    return () => {
      cancelled = true;
    };
  }, []);
  return headingRef;
}

function OpenConversation({ conversationId, onBack, expire }: ConversationPaneProps) {
  const { state, now, retry, loadOlder, send, markRead } = useConversation(conversationId, expire);
  const headingRef = useFocusOnOpen();
  // «Reintentar» desaparece al pulsarlo: el foco pasa al título para no perderse
  const retryAndFocus = () => {
    retry();
    headingRef.current?.focus();
  };
  return (
    <ConversationView
      state={state}
      now={now}
      onBack={onBack}
      onRetry={retryAndFocus}
      onLoadOlder={loadOlder}
      onSend={send}
      onMarkRead={markRead}
      headingRef={headingRef}
    />
  );
}

function MissingConversation({ onBack }: Pick<ConversationPaneProps, "onBack">) {
  const headingRef = useFocusOnOpen();
  return (
    <ConversationView
      state={NOT_FOUND}
      now={EPOCH}
      onBack={onBack}
      onRetry={NEVER}
      onLoadOlder={NEVER}
      onSend={NEVER_SENDS}
      onMarkRead={NEVER}
      headingRef={headingRef}
    />
  );
}

// Un id que no es un UUID v4 no existe: se dice «no encontrada» sin pedir nada
export function ConversationPane(props: ConversationPaneProps) {
  if (!isConversationId(props.conversationId)) return <MissingConversation onBack={props.onBack} />;
  return <OpenConversation key={props.conversationId} {...props} />;
}
