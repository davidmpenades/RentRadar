import type { Conversation, GetConversationOutcome, ListMessagesOutcome, Message, MessagePage } from "../api/messaging";
import { es } from "../i18n/es";
import { dayKey, formatDayLabel } from "./time";

export const MESSAGE_PAGE_SIZE = 30;
const ANNOUNCEMENT_CODE_POINTS = 120;
// Un píxel de redondeo basta para decir que el final está a la vista, sin tragarse un desplazamiento hacia arriba
const BOTTOM_TOLERANCE_PX = 8;

// El estado del bien se dice en texto y según el papel: «paused» solo existe para el propietario y «unavailable» para el interesado
export function assetStatusLabel(availability: "active" | "paused" | "available" | "unavailable"): string | null {
  if (availability === "paused") return es.messaging.assetStatus.paused;
  if (availability === "unavailable") return es.messaging.assetStatus.unavailable;
  return null;
}

const hasId = (messages: Message[]) => {
  const known = new Set(messages.map((message) => message.id));
  return (message: Message) => known.has(message.id);
};

// Une la última página con lo cargado: lo nuevo va detrás y nada se repite ni se pierde aunque la página sea más vieja que lo ya añadido
export function mergeLatest(current: Message[], latest: Message[]): Message[] {
  if (latest.length === 0) return current;
  if (current.length === 0) return latest;
  const inCurrent = hasId(current);
  // Sin ningún mensaje en común, hubo más de una página de novedades: la última página sustituye a lo cargado
  if (!latest.some(inCurrent)) return latest;
  const merged = [...current];
  let after = -1;
  for (const message of latest) {
    const index = merged.findIndex((known) => known.id === message.id);
    if (index >= 0) after = index;
    else {
      after += 1;
      merged.splice(after, 0, message);
    }
  }
  return merged;
}

export function prependOlder(current: Message[], older: Message[]): Message[] {
  const inCurrent = hasId(current);
  return [...older.filter((message) => !inCurrent(message)), ...current];
}

export function appendMessage(current: Message[], message: Message): Message[] {
  return hasId(current)(message) ? current : [...current, message];
}

// Lo que hay detrás del último mensaje que se conocía; si ese ya no está, todo es nuevo
export function appendedSince(messages: Message[], previousLastId: string | null): Message[] {
  if (previousLastId === null) return [];
  const index = messages.findIndex((message) => message.id === previousLastId);
  return messages.slice(index + 1);
}

export type DayGroup = { key: string; label: string; messages: Message[] };

// El día es el de Madrid, no el del dispositivo; el reloj entra como parámetro
export function groupByDay(messages: Message[], now: Date): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const message of messages) {
    const key = dayKey(message.created_at);
    const last = groups.at(-1);
    if (last?.key === key) last.messages.push(message);
    else groups.push({ key, label: formatDayLabel(message.created_at, now), messages: [message] });
  }
  return groups;
}

export type ScrollMetrics = { scrollTop: number; clientHeight: number; scrollHeight: number };

export function atBottom({ scrollTop, clientHeight, scrollHeight }: ScrollMetrics): boolean {
  return scrollHeight - scrollTop - clientHeight <= BOTTOM_TOLERANCE_PX;
}

// Lo propio siempre lleva al final; lo recibido solo si ya se estaba allí, y si no se ofrece volver
export function scrollDecision({ atBottom: isAtBottom, incoming }: { atBottom: boolean; incoming: boolean }): "stick" | "offerJump" {
  return !incoming || isAtBottom ? "stick" : "offerJump";
}

type ReadInput = { visible: boolean; atBottom: boolean; messages: Message[]; lastMarkedId: string | null };

// Hasta qué mensaje marcar como leído, o null si no toca: solo con la pestaña visible, el final a la vista y algo recibido sin marcar
export function readTarget({ visible, atBottom: isAtBottom, messages, lastMarkedId }: ReadInput): string | null {
  const last = messages.at(-1);
  if (!visible || !isAtBottom || !last || last.id === lastMarkedId) return null;
  const markedIndex = messages.findIndex((message) => message.id === lastMarkedId);
  const unmarked = messages.slice(markedIndex + 1);
  return unmarked.some((message) => !message.from_me) ? last.id : null;
}

// Una marca en vuelo a la vez: lo que llega mientras tanto se recuerda y, si la marca acierta, se marca después. Un fallo no se repite solo
export function createReadMarker(send: (upTo: string) => Promise<boolean>): (upTo: string) => void {
  let inFlight = false;
  let queued: string | null = null;

  async function run(upTo: string): Promise<void> {
    inFlight = true;
    const marked = await send(upTo).finally(() => {
      inFlight = false;
    });
    const next = queued;
    queued = null;
    if (marked && next !== null && next !== upTo) await run(next);
  }

  return (upTo) => {
    if (inFlight) queued = upTo;
    else void run(upTo);
  };
}

function oneLine(text: string): string {
  const flattened = text.replace(/\s+/g, " ").trim();
  const points = [...flattened];
  return points.length > ANNOUNCEMENT_CODE_POINTS ? `${points.slice(0, ANNOUNCEMENT_CODE_POINTS).join("")}…` : flattened;
}

// El mensaje que se anuncia lo escribe la otra parte: su papel es el contrario al propio
export function incomingAnnouncement(message: Message, role: Conversation["role"]): string {
  const party = role === "interested" ? es.messaging.party.owner : es.messaging.party.interested;
  return es.messaging.conversation.newMessage
    .replace("{party}", party.toLocaleLowerCase("es"))
    .replace("{text}", oneLine(message.text));
}

export type ConversationFailure = "network" | "timeout" | "server" | "throttled" | "invalid" | "unexpected";

type SettledConversation = GetConversationOutcome | { kind: "failed"; reason: "unexpected" };
type SettledMessages = ListMessagesOutcome | { kind: "failed"; reason: "unexpected" };

export type ConversationLoadResult =
  | { kind: "loaded"; conversation: Conversation; page: MessagePage }
  | { kind: "notFound" }
  // La sesión caducada no es un estado de la conversación: la página la resuelve fuera
  | { kind: "expired" }
  | { kind: "error"; failure: ConversationFailure };

const KNOWN_FAILURES = ["network", "timeout", "server", "invalid"] as const;

export function conversationFailure(outcome: Exclude<SettledConversation | SettledMessages, { kind: "loaded" }>): ConversationFailure {
  if (outcome.kind === "throttled") return "throttled";
  if (outcome.kind === "rejected") return "invalid";
  if (outcome.kind === "failed") return KNOWN_FAILURES.find((failure) => failure === outcome.reason) ?? "unexpected";
  return "unexpected";
}

// La conversación y su historial se piden a la vez: la sesión caducada gana al 404, y este a cualquier fallo
export function conversationLoadResult(conversation: SettledConversation, messages: SettledMessages): ConversationLoadResult {
  if (conversation.kind === "expired" || messages.kind === "expired") return { kind: "expired" };
  if (conversation.kind === "notFound" || messages.kind === "notFound") return { kind: "notFound" };
  if (conversation.kind !== "loaded") return { kind: "error", failure: conversationFailure(conversation) };
  if (messages.kind !== "loaded") return { kind: "error", failure: conversationFailure(messages) };
  return { kind: "loaded", conversation: conversation.conversation, page: messages.page };
}

export type ConversationState = {
  status: "loading" | "ready" | "notFound" | "error";
  conversation: Conversation | null;
  messages: Message[];
  hasOlder: boolean;
  loadingOlder: boolean;
  olderFailure: ConversationFailure | null;
  // De la carga inicial
  failure: ConversationFailure | null;
  // Hasta qué mensaje se ha marcado como leído con éxito
  markedUpTo: string | null;
  // Último mensaje de la otra parte que llegó con la conversación abierta
  incoming: Message | null;
};

export const INITIAL_CONVERSATION: ConversationState = {
  status: "loading",
  conversation: null,
  messages: [],
  hasOlder: false,
  loadingOlder: false,
  olderFailure: null,
  failure: null,
  markedUpTo: null,
  incoming: null,
};

export type ConversationEvent =
  | { type: "retry" }
  | { type: "loaded"; conversation: Conversation; page: MessagePage }
  | { type: "notFound" }
  | { type: "failed"; failure: ConversationFailure }
  | { type: "refreshed"; page: MessagePage }
  | { type: "olderStarted" }
  | { type: "olderLoaded"; page: MessagePage }
  | { type: "olderFailed"; failure: ConversationFailure }
  | { type: "sent"; message: Message }
  | { type: "marked"; upTo: string };

export function conversationReducer(state: ConversationState, event: ConversationEvent): ConversationState {
  switch (event.type) {
    case "retry":
      return INITIAL_CONVERSATION;
    case "loaded":
      return { ...INITIAL_CONVERSATION, status: "ready", conversation: event.conversation, messages: event.page.results, hasOlder: event.page.has_more };
    case "notFound":
      return { ...INITIAL_CONVERSATION, status: "notFound" };
    case "failed":
      return { ...INITIAL_CONVERSATION, status: "error", failure: event.failure };
    case "refreshed": {
      if (state.status !== "ready") return state;
      const messages = mergeLatest(state.messages, event.page.results);
      const overlapped = event.page.results.some(hasId(state.messages));
      const received = appendedSince(messages, state.messages.at(-1)?.id ?? null).filter((message) => !message.from_me);
      return {
        ...state,
        messages,
        hasOlder: overlapped || state.messages.length === 0 ? state.hasOlder : event.page.has_more,
        incoming: received.at(-1) ?? state.incoming,
      };
    }
    case "olderStarted":
      return { ...state, loadingOlder: true, olderFailure: null };
    case "olderLoaded":
      return { ...state, messages: prependOlder(state.messages, event.page.results), hasOlder: event.page.has_more, loadingOlder: false };
    case "olderFailed":
      return { ...state, loadingOlder: false, olderFailure: event.failure };
    case "sent":
      return { ...state, messages: appendMessage(state.messages, event.message) };
    case "marked":
      return { ...state, markedUpTo: event.upTo };
  }
}

// Lo que la región de estado anuncia en cada momento
export function conversationStatusText(state: ConversationState): string {
  const text = es.messaging.conversation;
  if (state.status === "loading") return text.loading;
  if (state.status === "error" && state.failure) return text.errors[state.failure];
  if (state.status !== "ready") return "";
  if (state.olderFailure) return text.errors[state.olderFailure];
  if (state.loadingOlder) return text.loadingOlder;
  if (state.incoming && state.conversation) return incomingAnnouncement(state.incoming, state.conversation.role);
  return "";
}
