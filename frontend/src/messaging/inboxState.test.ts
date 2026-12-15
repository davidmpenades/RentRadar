import { describe, expect, it } from "vitest";

import type { ConversationListItem, ConversationPage } from "../api/messaging";
import { es } from "../i18n/es";
import {
  INITIAL_INBOX,
  inboxReducer,
  inboxStatusText,
  inboxView,
  mergeInboxPages,
  previewText,
  refreshFirstPage,
  unreadPill,
  type InboxState,
} from "./inboxState";

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

// El minuto del instante fija la actividad: más minutos, más reciente
const item = (n: number, minute: number): ConversationListItem => ({
  id: uuid(n),
  role: "interested",
  other_display_name: null,
  other_party_deleted: false,
  asset: { id: uuid(900 + n), title: `Bien ${n}`, category_slug: "kayak", photo_id: null, availability: "available" },
  activity_at: `2026-12-10T10:${String(minute).padStart(2, "0")}:00Z`,
  unread_count: 0,
  last_message: { preview: "Hola", created_at: "2026-12-10T10:00:00Z", from_me: false },
});

const page = (items: ConversationListItem[], next: string | null = null): ConversationPage => ({
  results: items,
  next_cursor: next,
});

const ids = (items: ConversationListItem[]) => items.map((entry) => entry.id);

describe("inboxView", () => {
  it("una página cargada pasa tal cual", () => {
    const loaded = page([item(1, 5)]);
    expect(inboxView({ kind: "loaded", page: loaded })).toEqual({ kind: "page", page: loaded });
  });

  it("la sesión caducada no es un estado de la lista: sale aparte", () => {
    expect(inboxView({ kind: "expired" })).toEqual({ kind: "expired" });
  });

  it("los fallos conocidos conservan su motivo", () => {
    for (const reason of ["network", "timeout", "server", "invalid"] as const) {
      expect(inboxView({ kind: "failed", reason })).toEqual({ kind: "error", failure: reason });
    }
    expect(inboxView({ kind: "throttled", retryAfterSeconds: 5 })).toEqual({ kind: "error", failure: "throttled" });
  });

  it("lo demás se dice como error inesperado", () => {
    expect(inboxView({ kind: "failed", reason: "unexpected" })).toEqual({ kind: "error", failure: "unexpected" });
    expect(inboxView({ kind: "failed", reason: "csrf" })).toEqual({ kind: "error", failure: "unexpected" });
    expect(inboxView({ kind: "notFound" })).toEqual({ kind: "error", failure: "unexpected" });
    expect(inboxView({ kind: "rejected", codes: ["cursor_invalid"] })).toEqual({ kind: "error", failure: "invalid" });
  });
});

describe("mergeInboxPages", () => {
  it("añade la página siguiente al final y toma su cursor", () => {
    const merged = mergeInboxPages({ items: [item(1, 9), item(2, 8)], nextCursor: "a" }, page([item(3, 7)], "b"));
    expect(ids(merged.items)).toEqual([uuid(1), uuid(2), uuid(3)]);
    expect(merged.nextCursor).toBe("b");
  });

  it("no repite una conversación que ya estaba", () => {
    const merged = mergeInboxPages({ items: [item(1, 9), item(2, 8)], nextCursor: "a" }, page([item(2, 8), item(3, 7)]));
    expect(ids(merged.items)).toEqual([uuid(1), uuid(2), uuid(3)]);
    expect(merged.nextCursor).toBeNull();
  });

  it("no repite una conversación dentro de la propia página", () => {
    const merged = mergeInboxPages({ items: [], nextCursor: null }, page([item(1, 9), item(1, 9)]));
    expect(ids(merged.items)).toEqual([uuid(1)]);
  });
});

describe("refreshFirstPage", () => {
  it("sustituye la primera página por la nueva", () => {
    const refreshed = refreshFirstPage({ items: [item(1, 5)], nextCursor: null }, page([item(1, 9)]));
    expect(refreshed.items).toEqual([item(1, 9)]);
  });

  it("sube la conversación con actividad nueva y añade las nuevas arriba", () => {
    const current = { items: [item(1, 9), item(2, 8), item(3, 7)], nextCursor: null };
    const refreshed = refreshFirstPage(current, page([item(3, 12), item(4, 11), item(1, 9), item(2, 8)]));
    expect(ids(refreshed.items)).toEqual([uuid(3), uuid(4), uuid(1), uuid(2)]);
  });

  it("conserva las ya cargadas después que la primera página no trae", () => {
    const current = { items: [item(1, 9), item(2, 8), item(3, 7), item(4, 6)], nextCursor: "tras-4" };
    const refreshed = refreshFirstPage(current, page([item(5, 12), item(1, 9)], "tras-1"));
    expect(ids(refreshed.items)).toEqual([uuid(5), uuid(1), uuid(2), uuid(3), uuid(4)]);
    expect(refreshed.nextCursor).toBe("tras-4");
  });

  it("si solo estaba la primera página, toma el cursor de la nueva", () => {
    const refreshed = refreshFirstPage({ items: [item(1, 9), item(2, 8)], nextCursor: "viejo" }, page([item(2, 12), item(1, 9)], "nuevo"));
    expect(refreshed.nextCursor).toBe("nuevo");
  });

  it("no repite una conversación que sube desde la segunda página", () => {
    const current = { items: [item(1, 9), item(2, 8), item(3, 7)], nextCursor: "c" };
    const refreshed = refreshFirstPage(current, page([item(3, 12), item(1, 9)], "x"));
    expect(ids(refreshed.items)).toEqual([uuid(3), uuid(1), uuid(2)]);
  });

  it("ordena por actividad también lo conservado de antes", () => {
    const refreshed = refreshFirstPage({ items: [item(9, 50)], nextCursor: "c" }, page([item(1, 10)], "x"));
    expect(ids(refreshed.items)).toEqual([uuid(9), uuid(1)]);
  });

  it("a igual actividad conserva el orden de la página", () => {
    const refreshed = refreshFirstPage({ items: [], nextCursor: null }, page([item(2, 9), item(1, 9)]));
    expect(ids(refreshed.items)).toEqual([uuid(2), uuid(1)]);
  });
});

describe("inboxReducer", () => {
  const ready = (items: ConversationListItem[], nextCursor: string | null = null): InboxState => ({
    status: "ready",
    items,
    nextCursor,
    loadingMore: false,
    failure: null,
  });

  it("empieza cargando y sin conversaciones", () => {
    expect(INITIAL_INBOX).toEqual({ status: "loading", items: [], nextCursor: null, loadingMore: false, failure: null });
  });

  it("la primera página la deja lista, con su cursor", () => {
    const next = inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([item(1, 9)], "c") });
    expect(next).toEqual(ready([item(1, 9)], "c"));
  });

  it("un fallo de la primera carga deja el error y ninguna conversación", () => {
    const next = inboxReducer(INITIAL_INBOX, { type: "firstPageFailed", failure: "network" });
    expect(next.status).toBe("error");
    expect(next.failure).toBe("network");
    expect(next.items).toEqual([]);
  });

  it("un fallo al refrescar no borra la lista que ya se ve", () => {
    const state = ready([item(1, 9)]);
    expect(inboxReducer(state, { type: "firstPageFailed", failure: "server" })).toBe(state);
  });

  it("marcar una conversación como leída pone a cero sus no leídos sin tocar el resto", () => {
    const unread = (n: number, count: number) => ({ ...item(n, 9), unread_count: count });
    const state = ready([unread(1, 3), unread(2, 1)]);

    const next = inboxReducer(state, { type: "read", conversationId: uuid(1) });

    expect(next.items.map((entry) => entry.unread_count)).toEqual([0, 1]);
  });

  it("marcar una conversación que no está cargada deja el estado igual", () => {
    const state = ready([item(1, 9)]);
    expect(inboxReducer(state, { type: "read", conversationId: uuid(77) })).toBe(state);
  });

  it("tras un error, una página nueva lo deja listo", () => {
    const failed = inboxReducer(INITIAL_INBOX, { type: "firstPageFailed", failure: "timeout" });
    const next = inboxReducer(failed, { type: "firstPage", page: page([item(1, 9)]) });
    expect(next).toEqual(ready([item(1, 9)]));
  });

  it("una página nueva con la lista lista la refresca y conserva lo cargado después", () => {
    const state = ready([item(1, 9), item(2, 8), item(3, 7)], "c3");
    const next = inboxReducer(state, { type: "firstPage", page: page([item(3, 12), item(1, 9)], "c1") });
    expect(ids(next.items)).toEqual([uuid(3), uuid(1), uuid(2)]);
    expect(next.nextCursor).toBe("c3");
  });

  it("reintentar vuelve a cargando y sin error", () => {
    const failed = inboxReducer(INITIAL_INBOX, { type: "firstPageFailed", failure: "network" });
    expect(inboxReducer(failed, { type: "retry" })).toEqual(INITIAL_INBOX);
  });

  it("cargar más marca la carga y borra el error anterior", () => {
    const state: InboxState = { ...ready([item(1, 9)], "c"), failure: "network" };
    const next = inboxReducer(state, { type: "moreStarted" });
    expect(next.loadingMore).toBe(true);
    expect(next.failure).toBeNull();
  });

  it("la página de más se añade sin repetir y se toma su cursor", () => {
    const state = { ...ready([item(1, 9), item(2, 8)], "c"), loadingMore: true };
    const next = inboxReducer(state, { type: "morePage", page: page([item(2, 8), item(3, 7)], null) });
    expect(ids(next.items)).toEqual([uuid(1), uuid(2), uuid(3)]);
    expect(next.nextCursor).toBeNull();
    expect(next.loadingMore).toBe(false);
  });

  it("un fallo al cargar más conserva la lista y el cursor, y lo dice", () => {
    const state = { ...ready([item(1, 9)], "c"), loadingMore: true };
    const next = inboxReducer(state, { type: "moreFailed", failure: "timeout" });
    expect(next.items).toEqual([item(1, 9)]);
    expect(next.nextCursor).toBe("c");
    expect(next.loadingMore).toBe(false);
    expect(next.failure).toBe("timeout");
    expect(next.status).toBe("ready");
  });
});

describe("inboxStatusText", () => {
  it("anuncia cada estado", () => {
    expect(inboxStatusText(INITIAL_INBOX)).toBe(es.messaging.inbox.loading);
    expect(inboxStatusText(inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([]) }))).toBe(es.messaging.inbox.empty);
    expect(inboxStatusText(inboxReducer(INITIAL_INBOX, { type: "firstPageFailed", failure: "server" }))).toBe(
      es.messaging.inbox.errors.server,
    );
  });

  it("cuenta las conversaciones en singular y en plural", () => {
    const one = inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([item(1, 9)]) });
    const two = inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([item(1, 9), item(2, 8)]) });
    expect(inboxStatusText(one)).toBe("1 conversación");
    expect(inboxStatusText(two)).toBe("2 conversaciones");
  });

  it("con más por cargar no da el número como total", () => {
    const more = inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([item(1, 9), item(2, 8)], "c") });
    expect(inboxStatusText(more)).toBe("2 conversaciones cargadas. Hay más.");
  });

  it("mientras carga más y si falla, lo dice antes que el recuento", () => {
    const base = inboxReducer(INITIAL_INBOX, { type: "firstPage", page: page([item(1, 9)], "c") });
    const loading = inboxReducer(base, { type: "moreStarted" });
    expect(inboxStatusText(loading)).toBe(es.messaging.inbox.loadingMore);
    expect(inboxStatusText(inboxReducer(loading, { type: "moreFailed", failure: "network" }))).toBe(
      es.messaging.inbox.errors.network,
    );
  });
});

describe("previewText", () => {
  it("antepone «Tú: » si el último mensaje es propio", () => {
    expect(previewText({ preview: "Hola", created_at: "2026-12-10T10:00:00Z", from_me: true })).toBe("Tú: Hola");
  });

  it("deja tal cual el mensaje recibido", () => {
    expect(previewText({ preview: "Hola", created_at: "2026-12-10T10:00:00Z", from_me: false })).toBe("Hola");
  });
});

describe("unreadPill", () => {
  it("no pinta nada con 0", () => {
    expect(unreadPill(0)).toBeNull();
  });

  it("pinta el número y «99+» desde 100", () => {
    expect(unreadPill(1)).toBe("1");
    expect(unreadPill(99)).toBe("99");
    expect(unreadPill(100)).toBe("99+");
  });
});
