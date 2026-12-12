import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";

import type { Message } from "../api/messaging";
import { appendedSince, atBottom, scrollDecision } from "./conversationState";

const subscribeVisibility = (notify: () => void) => {
  document.addEventListener("visibilitychange", notify);
  return () => document.removeEventListener("visibilitychange", notify);
};

// El renderizado en servidor de los tests no tiene documento: allí la pestaña cuenta como visible
export function useTabVisible(): boolean {
  return useSyncExternalStore(subscribeVisibility, () => !document.hidden, () => true);
}

type Snapshot = { firstId: string | null; lastId: string | null; height: number };

// Abre en el último mensaje, no tira de la vista al llegar uno más arriba y conserva la posición al cargar anteriores
export function useMessageScroll(messages: Message[]) {
  const scrollerRef = useRef<HTMLDivElement>(null);
  const bottomRef = useRef(true);
  const previous = useRef<Snapshot | null>(null);
  const [bottom, setBottom] = useState(true);
  // Hasta qué mensaje llegó la vista estando al final: lo que pase de ahí y esté fuera de vista se ofrece con «Ir al último»
  const [seenLastId, setSeenLastId] = useState<string | null>(null);
  const lastId = messages.at(-1)?.id ?? null;

  useLayoutEffect(() => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    const before = previous.current;
    const firstId = messages[0]?.id ?? null;
    const toBottom = () => {
      scroller.scrollTop = scroller.scrollHeight;
    };
    if (before === null) toBottom();
    else if (lastId !== before.lastId) {
      const incoming = appendedSince(messages, before.lastId).some((message) => !message.from_me);
      if (scrollDecision({ atBottom: bottomRef.current, incoming }) === "stick") toBottom();
    } else if (firstId !== before.firstId) {
      scroller.scrollTop += scroller.scrollHeight - before.height;
    }
    previous.current = { firstId, lastId, height: scroller.scrollHeight };
  }, [messages, lastId]);

  // Si la zona cambia de tamaño (el redactor crece, gira la pantalla, sale el teclado), quien estaba al final sigue en él
  useEffect(() => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    const observer = new ResizeObserver(() => {
      if (bottomRef.current) scroller.scrollTop = scroller.scrollHeight;
    });
    observer.observe(scroller);
    const list = scroller.querySelector("ol");
    if (list) observer.observe(list);
    return () => observer.disconnect();
  }, []);

  const onScroll = useCallback(() => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    const isBottom = atBottom(scroller);
    bottomRef.current = isBottom;
    setBottom(isBottom);
    if (isBottom) setSeenLastId(lastId);
  }, [lastId]);

  const jumpToEnd = useCallback(() => {
    const scroller = scrollerRef.current;
    if (!scroller) return;
    scroller.scrollTop = scroller.scrollHeight;
    scroller.focus();
  }, []);

  const showJump = !bottom && lastId !== null && lastId !== seenLastId;
  return { scrollerRef, atBottom: bottom, showJump, onScroll, jumpToEnd };
}
