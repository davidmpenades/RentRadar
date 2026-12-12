import { z } from "zod";

import { publicIdSchema } from "../api/messaging";
import { closeAction, reconnectDelay, shouldReconnectNow, STABLE_AFTER_MS } from "./reconnect";

// Un aviso es una pista: sin texto, sin remitente y sin datos del bien
export const noticeSchema = z.strictObject({
  type: z.literal("conversation.changed"),
  conversation_id: publicIdSchema,
  unread_conversations: z.int().min(0),
});

export type RealtimeNotice = { conversationId: string; unreadConversations: number };

// Muy por encima de un aviso real: una trama mayor no se analiza
const MAX_NOTICE_LENGTH = 1024;
const NORMAL_CLOSE = 1000;

// Devuelve null ante cualquier trama que no sea un aviso válido: se ignora sin error
export function parseNotice(data: unknown): RealtimeNotice | null {
  if (typeof data !== "string" || data.length > MAX_NOTICE_LENGTH) return null;
  let json: unknown;
  try {
    json = JSON.parse(data);
  } catch {
    return null;
  }
  const parsed = noticeSchema.safeParse(json);
  if (!parsed.success) return null;
  return { conversationId: parsed.data.conversation_id, unreadConversations: parsed.data.unread_conversations };
}

export function realtimeUrl(location: { protocol: string; host: string }): string {
  const scheme = location.protocol === "https:" ? "wss:" : "ws:";
  return `${scheme}//${location.host}/ws/messaging/`;
}

// Lo que el cliente usa de un WebSocket: el real encaja, y los tests inyectan uno falso
export type RealtimeSocket = {
  onopen: ((event: Event) => void) | null;
  onmessage: ((event: MessageEvent) => void) | null;
  onclose: ((event: CloseEvent) => void) | null;
  onerror: ((event: Event) => void) | null;
  close(code?: number): void;
};

export type RealtimeStatus = "open" | "down" | "rejected" | "off";
type State = RealtimeStatus | "connecting";

type ClientOptions<Handle> = {
  url: string;
  createSocket: (url: string) => RealtimeSocket;
  setTimer: (callback: () => void, ms: number) => Handle;
  clearTimer: (handle: Handle) => void;
  random: () => number;
  isHidden: () => boolean;
  isOnline: () => boolean;
  onNotice: (notice: RealtimeNotice) => void;
  onStatus: (status: RealtimeStatus) => void;
  onRejected: (code: number) => void;
  // Tras una caída, los avisos perdidos se recuperan pidiendo por la vía normal
  onReconnected: () => void;
};

export type RealtimeClient = {
  start(): void;
  stop(): void;
  getStatus(): State;
  visibilityChanged(): void;
  networkOnline(): void;
};

export function createRealtimeClient<Handle>(options: ClientOptions<Handle>): RealtimeClient {
  const { url, createSocket, setTimer, clearTimer, random, isHidden, isOnline } = options;
  let state: State = "off";
  let reported: RealtimeStatus = "off";
  let socket: RealtimeSocket | null = null;
  let retryTimer: Handle | null = null;
  let stableTimer: Handle | null = null;
  let attempt = 0;
  let reloadPending = false;

  function report(status: RealtimeStatus) {
    if (status === reported) return;
    reported = status;
    options.onStatus(status);
  }

  function clearRetry() {
    if (retryTimer === null) return;
    clearTimer(retryTimer);
    retryTimer = null;
  }

  function clearStable() {
    if (stableTimer === null) return;
    clearTimer(stableTimer);
    stableTimer = null;
  }

  function canConnect(): boolean {
    return shouldReconnectNow({ hidden: isHidden(), online: isOnline() });
  }

  function connect() {
    clearRetry();
    state = "connecting";
    const current = createSocket(url);
    socket = current;
    // Un socket sustituido o parado ya no manda: sus eventos tardíos se descartan
    const isCurrent = () => socket === current;
    current.onopen = () => {
      if (!isCurrent()) return;
      state = "open";
      report("open");
      clearStable();
      stableTimer = setTimer(() => {
        stableTimer = null;
        attempt = 0;
      }, STABLE_AFTER_MS);
      if (reloadPending) {
        reloadPending = false;
        options.onReconnected();
      }
    };
    current.onmessage = (event) => {
      if (!isCurrent()) return;
      const notice = parseNotice(event.data);
      if (notice) options.onNotice(notice);
    };
    current.onclose = (event) => {
      if (!isCurrent()) return;
      socket = null;
      clearStable();
      handleClose(event.code);
    };
  }

  function waitThenConnect(delayMs: number) {
    state = "down";
    report("down");
    // Oculta o sin red no se programa nada: visibilityChanged y networkOnline lo retoman
    if (!canConnect()) return;
    retryTimer = setTimer(() => {
      retryTimer = null;
      if (canConnect()) connect();
    }, delayMs);
  }

  function handleClose(code: number) {
    const action = closeAction(code);
    if (action === "stop") {
      state = "rejected";
      report("rejected");
      options.onRejected(code);
      return;
    }
    reloadPending = true;
    if (action === "retryNow") {
      attempt = 0;
      if (canConnect()) connect();
      else waitThenConnect(0);
      return;
    }
    const delay = reconnectDelay(attempt, random);
    attempt += 1;
    waitThenConnect(delay);
  }

  function start() {
    if (state !== "off" && state !== "rejected") return;
    attempt = 0;
    reloadPending = false;
    connect();
  }

  function stop() {
    if (state === "off") return;
    clearRetry();
    clearStable();
    const closing = socket;
    socket = null;
    state = "off";
    closing?.close(NORMAL_CLOSE);
    report("off");
  }

  function visibilityChanged() {
    if (isHidden()) {
      clearRetry();
      return;
    }
    reconnectIfWaiting();
  }

  function networkOnline() {
    reconnectIfWaiting();
  }

  function reconnectIfWaiting() {
    if (state !== "down" || socket !== null || !canConnect()) return;
    connect();
  }

  return { start, stop, getStatus: () => state, visibilityChanged, networkOnline };
}
