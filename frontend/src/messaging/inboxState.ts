import type { ConversationListItem, ConversationPage, ListConversationsOutcome } from "../api/messaging";
import { es } from "../i18n/es";

export type InboxFailure = "network" | "timeout" | "server" | "throttled" | "invalid" | "unexpected";

type SettledList = ListConversationsOutcome | { kind: "failed"; reason: "unexpected" };

export type InboxResult =
  | { kind: "page"; page: ConversationPage }
  // La sesión caducada no es un estado de la lista: la página la resuelve fuera
  | { kind: "expired" }
  | { kind: "error"; failure: InboxFailure };

const KNOWN_FAILURES = ["network", "timeout", "server", "invalid"] as const;

export function inboxView(outcome: SettledList): InboxResult {
  if (outcome.kind === "loaded") return { kind: "page", page: outcome.page };
  if (outcome.kind === "expired") return outcome;
  if (outcome.kind === "throttled") return { kind: "error", failure: "throttled" };
  if (outcome.kind === "rejected") return { kind: "error", failure: "invalid" };
  if (outcome.kind === "failed") {
    const known = KNOWN_FAILURES.find((failure) => failure === outcome.reason);
    return { kind: "error", failure: known ?? "unexpected" };
  }
  return { kind: "error", failure: "unexpected" };
}

type Loaded = { items: ConversationListItem[]; nextCursor: string | null };

function withoutRepeats(items: ConversationListItem[], known: Set<string> = new Set()): ConversationListItem[] {
  const seen = new Set(known);
  return items.filter((item) => {
    if (seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  });
}

export function mergeInboxPages(current: Loaded, next: ConversationPage): Loaded {
  const known = new Set(current.items.map((item) => item.id));
  return { items: [...current.items, ...withoutRepeats(next.results, known)], nextCursor: next.next_cursor };
}

// Date.parse y no comparar textos: los desfases pueden diferir; el orden es estable, así que un empate conserva el de la página
function byActivityDescending(a: ConversationListItem, b: ConversationListItem): number {
  return Date.parse(b.activity_at) - Date.parse(a.activity_at);
}

// Sustituye la primera página y conserva lo cargado después: quien ya pidió «Cargar más» no pierde su sitio
export function refreshFirstPage(current: Loaded, first: ConversationPage): Loaded {
  const fresh = withoutRepeats(first.results);
  const freshIds = new Set(fresh.map((item) => item.id));
  const kept = current.items.filter((item) => !freshIds.has(item.id));
  return {
    items: [...fresh, ...kept].sort(byActivityDescending),
    nextCursor: kept.length > 0 ? current.nextCursor : first.next_cursor,
  };
}

export type InboxState = Loaded & {
  status: "loading" | "ready" | "error";
  loadingMore: boolean;
  // Con status «error», el de la carga inicial; con «ready», el del último «Cargar más»
  failure: InboxFailure | null;
};

export const INITIAL_INBOX: InboxState = { status: "loading", items: [], nextCursor: null, loadingMore: false, failure: null };

export type InboxEvent =
  | { type: "retry" }
  | { type: "firstPage"; page: ConversationPage }
  | { type: "firstPageFailed"; failure: InboxFailure }
  | { type: "moreStarted" }
  | { type: "morePage"; page: ConversationPage }
  | { type: "moreFailed"; failure: InboxFailure }
  | { type: "read"; conversationId: string };

export function inboxReducer(state: InboxState, event: InboxEvent): InboxState {
  switch (event.type) {
    case "retry":
      return INITIAL_INBOX;
    case "firstPage":
      // La misma petición sirve para la carga inicial y para refrescar tras un aviso
      if (state.status === "ready") return { ...state, ...refreshFirstPage(state, event.page) };
      return { ...INITIAL_INBOX, status: "ready", items: withoutRepeats(event.page.results), nextCursor: event.page.next_cursor };
    case "firstPageFailed":
      // Un refresco fallido no borra lo que ya se ve
      return state.status === "ready" ? state : { ...INITIAL_INBOX, status: "error", failure: event.failure };
    case "moreStarted":
      return { ...state, loadingMore: true, failure: null };
    case "morePage":
      return { ...state, ...mergeInboxPages(state, event.page), loadingMore: false };
    case "moreFailed":
      return { ...state, loadingMore: false, failure: event.failure };
    case "read": {
      const target = state.items.find((entry) => entry.id === event.conversationId);
      if (!target || target.unread_count === 0) return state;
      return { ...state, items: state.items.map((entry) => (entry === target ? { ...entry, unread_count: 0 } : entry)) };
    }
  }
}

// Lo que la región de estado anuncia en cada momento
export function inboxStatusText(state: InboxState): string {
  const text = es.messaging.inbox;
  if (state.status === "loading") return text.loading;
  if (state.failure) return text.errors[state.failure];
  if (state.loadingMore) return text.loadingMore;
  const count = state.items.length;
  if (count === 0) return text.empty;
  if (state.nextCursor !== null) return text.countMore.replace("{count}", String(count));
  return count === 1 ? text.countOne : text.countMany.replace("{count}", String(count));
}

export function previewText(lastMessage: ConversationListItem["last_message"]): string {
  return lastMessage.from_me ? `${es.messaging.inbox.youPrefix}${lastMessage.preview}` : lastMessage.preview;
}

const PILL_CEILING = 99;

export function unreadPill(count: number): string | null {
  if (count === 0) return null;
  return count > PILL_CEILING ? `${PILL_CEILING}+` : String(count);
}
