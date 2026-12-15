import { describe, expect, it } from "vitest";

import type { Conversation, GetConversationOutcome, ListMessagesOutcome, Message } from "../api/messaging";
import { es } from "../i18n/es";
import {
  appendedSince,
  appendMessage,
  assetStatusLabel,
  atBottom,
  conversationLoadResult,
  conversationReducer,
  conversationStatusText,
  createReadMarker,
  groupByDay,
  incomingAnnouncement,
  INITIAL_CONVERSATION,
  mergeLatest,
  prependOlder,
  readTarget,
  scrollDecision,
  type ConversationFailure,
  type ConversationState,
} from "./conversationState";

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;

const msg = (n: number, overrides: Partial<Message> = {}): Message => ({
  id: uuid(n),
  text: `mensaje ${n}`,
  created_at: "2026-12-12T10:00:00Z",
  from_me: false,
  ...overrides,
});

const ids = (messages: Message[]) => messages.map((m) => m.id);
const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, index) => msg(from + index));

const conversation: Conversation = {
  id: uuid(500),
  role: "interested",
  other_display_name: null,
  other_party_deleted: false,
  asset: { id: uuid(900), title: "Bien", category_slug: "kayak", photo_id: null, availability: "available" },
};

describe("assetStatusLabel", () => {
  it("un bien activo o disponible no lleva etiqueta", () => {
    expect(assetStatusLabel("active")).toBeNull();
    expect(assetStatusLabel("available")).toBeNull();
  });

  it("al propietario le dice «Pausado»", () => {
    expect(assetStatusLabel("paused")).toBe(es.messaging.assetStatus.paused);
  });

  it("al interesado le dice «No disponible»", () => {
    expect(assetStatusLabel("unavailable")).toBe(es.messaging.assetStatus.unavailable);
  });
});

describe("mergeLatest", () => {
  it("sin nada cargado, la página entera", () => {
    expect(ids(mergeLatest([], range(1, 3)))).toEqual(ids(range(1, 3)));
  });

  it("añade al final lo nuevo sin repetir lo que ya estaba", () => {
    expect(ids(mergeLatest(range(1, 4), range(3, 6)))).toEqual(ids(range(1, 6)));
  });

  it("conserva el historial más antiguo que ya se cargó", () => {
    expect(ids(mergeLatest(range(1, 30), range(25, 33)))).toEqual(ids(range(1, 33)));
  });

  it("una página vieja no borra un mensaje que ya se añadió desde la respuesta del envío", () => {
    expect(ids(mergeLatest(range(1, 5), range(1, 4)))).toEqual(ids(range(1, 5)));
  });

  it("la misma página dos veces no cambia nada", () => {
    expect(ids(mergeLatest(range(1, 5), range(1, 5)))).toEqual(ids(range(1, 5)));
  });

  it("si no hay solapamiento, llegaron tantos mensajes que la última página sustituye a lo cargado", () => {
    expect(ids(mergeLatest(range(1, 5), range(40, 69)))).toEqual(ids(range(40, 69)));
  });

  it("una página vacía no borra nada", () => {
    expect(ids(mergeLatest(range(1, 3), []))).toEqual(ids(range(1, 3)));
  });

  it("no repite ningún id", () => {
    const merged = mergeLatest([...range(1, 3), msg(9)], [msg(2), msg(3), msg(4), msg(9), msg(10)]);

    expect(new Set(ids(merged)).size).toBe(merged.length);
    expect(ids(merged)).toEqual([uuid(1), uuid(2), uuid(3), uuid(4), uuid(9), uuid(10)]);
  });
});

describe("prependOlder", () => {
  it("antepone la página anterior en su orden", () => {
    expect(ids(prependOlder(range(31, 60), range(1, 30)))).toEqual(ids(range(1, 60)));
  });

  it("no repite los que ya estaban ni salta ninguno", () => {
    expect(ids(prependOlder(range(10, 20), range(1, 12)))).toEqual(ids(range(1, 20)));
  });
});

describe("appendMessage", () => {
  it("añade el mensaje enviado al final", () => {
    expect(ids(appendMessage(range(1, 3), msg(4)))).toEqual(ids(range(1, 4)));
  });

  it("no lo duplica si el aviso ya lo trajo", () => {
    expect(ids(appendMessage(range(1, 4), msg(4)))).toEqual(ids(range(1, 4)));
  });
});

describe("appendedSince", () => {
  it("devuelve lo que hay después del último mensaje conocido", () => {
    expect(ids(appendedSince(range(1, 5), uuid(3)))).toEqual([uuid(4), uuid(5)]);
  });

  it("sin cambios no devuelve nada", () => {
    expect(appendedSince(range(1, 5), uuid(5))).toEqual([]);
  });

  it("sin mensaje previo, no hay nada «nuevo»", () => {
    expect(appendedSince(range(1, 5), null)).toEqual([]);
  });

  it("si el último conocido ya no está, todo es nuevo", () => {
    expect(ids(appendedSince(range(40, 42), uuid(3)))).toEqual(ids(range(40, 42)));
  });
});

describe("groupByDay", () => {
  const now = new Date("2026-12-12T12:00:00Z");

  it("agrupa por día de Madrid y no por el del dispositivo", () => {
    // 23:30 UTC del 11 ya es el 12 en Madrid (UTC+1): comparte día con el de las 08:00
    const groups = groupByDay(
      [
        msg(1, { created_at: "2026-12-10T10:00:00Z" }),
        msg(2, { created_at: "2026-12-11T23:30:00Z" }),
        msg(3, { created_at: "2026-12-12T08:00:00Z" }),
      ],
      now,
    );

    expect(groups.map((group) => group.key)).toEqual(["2026-12-10", "2026-12-12"]);
    expect(groups[1]?.messages.map((m) => m.id)).toEqual([uuid(2), uuid(3)]);
  });

  it("etiqueta hoy, ayer y el resto con su fecha", () => {
    const groups = groupByDay(
      [
        msg(1, { created_at: "2026-12-07T10:00:00Z" }),
        msg(2, { created_at: "2026-12-11T10:00:00Z" }),
        msg(3, { created_at: "2026-12-12T10:00:00Z" }),
      ],
      now,
    );

    expect(groups.map((group) => group.label)).toEqual(["lunes, 7 de diciembre", "Ayer", "Hoy"]);
  });

  it("sin mensajes no hay grupos", () => {
    expect(groupByDay([], now)).toEqual([]);
  });

  it("conserva el orden de los mensajes", () => {
    const groups = groupByDay(range(1, 4), now);

    expect(groups).toHaveLength(1);
    expect(ids(groups[0]?.messages ?? [])).toEqual(ids(range(1, 4)));
  });
});

describe("atBottom", () => {
  it("con el final a la vista", () => {
    expect(atBottom({ scrollTop: 600, clientHeight: 400, scrollHeight: 1000 })).toBe(true);
  });

  it("admite una fracción de píxel por redondeo", () => {
    expect(atBottom({ scrollTop: 599.4, clientHeight: 400, scrollHeight: 1000 })).toBe(true);
  });

  it("más arriba no", () => {
    expect(atBottom({ scrollTop: 500, clientHeight: 400, scrollHeight: 1000 })).toBe(false);
  });

  it("sin desbordamiento siempre está al final", () => {
    expect(atBottom({ scrollTop: 0, clientHeight: 400, scrollHeight: 400 })).toBe(true);
  });
});

describe("scrollDecision", () => {
  it("un mensaje recibido con el final a la vista sigue al final", () => {
    expect(scrollDecision({ atBottom: true, incoming: true })).toBe("stick");
  });

  it("un mensaje recibido con la vista más arriba no tira de ella y ofrece volver", () => {
    expect(scrollDecision({ atBottom: false, incoming: true })).toBe("offerJump");
  });

  it("lo que envía uno mismo siempre lleva al final", () => {
    expect(scrollDecision({ atBottom: false, incoming: false })).toBe("stick");
    expect(scrollDecision({ atBottom: true, incoming: false })).toBe("stick");
  });
});

describe("readTarget", () => {
  const base = { visible: true, atBottom: true, lastMarkedId: null as string | null };

  it("con la pestaña visible, el final a la vista y algo recibido, marca hasta el último mostrado", () => {
    expect(readTarget({ ...base, messages: range(1, 5) })).toBe(uuid(5));
  });

  it("con la pestaña oculta no marca", () => {
    expect(readTarget({ ...base, visible: false, messages: range(1, 5) })).toBeNull();
  });

  it("con la vista más arriba no marca", () => {
    expect(readTarget({ ...base, atBottom: false, messages: range(1, 5) })).toBeNull();
  });

  it("si ya se marcó hasta el último, no repite", () => {
    expect(readTarget({ ...base, lastMarkedId: uuid(5), messages: range(1, 5) })).toBeNull();
  });

  it("al llegar un mensaje nuevo marca hasta él", () => {
    expect(readTarget({ ...base, lastMarkedId: uuid(5), messages: range(1, 6) })).toBe(uuid(6));
  });

  it("si lo nuevo es solo propio, no marca", () => {
    const messages = [...range(1, 5), msg(6, { from_me: true })];

    expect(readTarget({ ...base, lastMarkedId: uuid(5), messages })).toBeNull();
  });

  it("si todo lo mostrado es propio, no hay nada que marcar", () => {
    expect(readTarget({ ...base, messages: [msg(1, { from_me: true }), msg(2, { from_me: true })] })).toBeNull();
  });

  it("sin mensajes no marca", () => {
    expect(readTarget({ ...base, messages: [] })).toBeNull();
  });

  it("si el último es propio pero hay recibidos sin marcar, marca hasta el último", () => {
    const messages = [msg(1), msg(2), msg(3, { from_me: true })];

    expect(readTarget({ ...base, messages })).toBe(uuid(3));
  });

  it("tras un fallo, lastMarkedId no cambia y la siguiente ocasión lo reintenta", () => {
    // El fallo no toca el estado: con lo mismo vuelve a pedir el mismo objetivo
    const input = { ...base, lastMarkedId: uuid(2), messages: range(1, 4) };

    expect(readTarget(input)).toBe(uuid(4));
    expect(readTarget(input)).toBe(uuid(4));
  });
});

describe("incomingAnnouncement", () => {
  it("dice quién escribe y el texto", () => {
    expect(incomingAnnouncement(msg(1, { text: "¿Sigue libre?" }), "interested")).toBe("Nuevo mensaje del propietario: ¿Sigue libre?");
    expect(incomingAnnouncement(msg(1, { text: "Sí" }), "owner")).toBe("Nuevo mensaje del interesado: Sí");
  });

  it("recorta a 120 puntos de código y quita los saltos de línea", () => {
    const text = incomingAnnouncement(msg(1, { text: `${"a".repeat(200)}\nfin` }), "owner");

    expect(text).toBe(`Nuevo mensaje del interesado: ${"a".repeat(120)}…`);
  });

  it("no parte un emoji al recortar", () => {
    const text = incomingAnnouncement(msg(1, { text: "😀".repeat(130) }), "owner");

    expect(text.endsWith(`${"😀".repeat(120)}…`)).toBe(true);
  });

  it("junta los saltos de línea en un espacio", () => {
    expect(incomingAnnouncement(msg(1, { text: "uno\n\ndos" }), "owner")).toBe("Nuevo mensaje del interesado: uno dos");
  });
});

describe("conversationLoadResult", () => {
  const loadedConversation: GetConversationOutcome = { kind: "loaded", conversation };
  const loadedPage: ListMessagesOutcome = { kind: "loaded", page: { results: range(1, 3), has_more: true } };

  it("con las dos respuestas, cargada", () => {
    expect(conversationLoadResult(loadedConversation, loadedPage)).toEqual({
      kind: "loaded",
      conversation,
      page: { results: range(1, 3), has_more: true },
    });
  });

  it("si cualquiera dice 404, no encontrada", () => {
    expect(conversationLoadResult({ kind: "notFound" }, loadedPage)).toEqual({ kind: "notFound" });
    expect(conversationLoadResult(loadedConversation, { kind: "notFound" })).toEqual({ kind: "notFound" });
  });

  it("si cualquiera dice 401, sesión caducada, aunque la otra falle", () => {
    expect(conversationLoadResult({ kind: "expired" }, { kind: "notFound" })).toEqual({ kind: "expired" });
    expect(conversationLoadResult({ kind: "failed", reason: "network" }, { kind: "expired" })).toEqual({ kind: "expired" });
  });

  const failures: [GetConversationOutcome | { kind: "failed"; reason: "unexpected" }, ConversationFailure][] = [
    [{ kind: "failed", reason: "network" }, "network"],
    [{ kind: "failed", reason: "timeout" }, "timeout"],
    [{ kind: "failed", reason: "server" }, "server"],
    [{ kind: "failed", reason: "invalid" }, "invalid"],
    [{ kind: "failed", reason: "request" }, "unexpected"],
    [{ kind: "failed", reason: "unexpected" }, "unexpected"],
    [{ kind: "throttled", retryAfterSeconds: 3 }, "throttled"],
    [{ kind: "rejected", codes: ["limit_invalid"] }, "invalid"],
  ];
  it.each(failures)("un fallo %j es el error %s", (outcome, failure) => {
    expect(conversationLoadResult(outcome, loadedPage)).toEqual({ kind: "error", failure });
  });
});

describe("conversationReducer", () => {
  const ready = (extra: Partial<ConversationState> = {}): ConversationState => ({
    ...INITIAL_CONVERSATION,
    status: "ready",
    conversation,
    messages: range(1, 5),
    hasOlder: true,
    ...extra,
  });

  it("empieza cargando", () => {
    expect(INITIAL_CONVERSATION.status).toBe("loading");
  });

  it("al cargar guarda la conversación, la página y si hay anteriores", () => {
    const state = conversationReducer(INITIAL_CONVERSATION, {
      type: "loaded",
      conversation,
      page: { results: range(1, 3), has_more: true },
    });

    expect(state.status).toBe("ready");
    expect(state.conversation).toBe(conversation);
    expect(ids(state.messages)).toEqual(ids(range(1, 3)));
    expect(state.hasOlder).toBe(true);
    expect(state.incoming).toBeNull();
  });

  it("un 404 y un fallo de carga son estados propios", () => {
    expect(conversationReducer(INITIAL_CONVERSATION, { type: "notFound" }).status).toBe("notFound");
    const failed = conversationReducer(INITIAL_CONVERSATION, { type: "failed", failure: "network" });

    expect(failed.status).toBe("error");
    expect(failed.failure).toBe("network");
  });

  it("reintentar vuelve a cargando", () => {
    const failed = conversationReducer(INITIAL_CONVERSATION, { type: "failed", failure: "network" });

    expect(conversationReducer(failed, { type: "retry" })).toEqual(INITIAL_CONVERSATION);
  });

  it("refrescar fusiona la última página y anota el mensaje recibido", () => {
    const state = conversationReducer(ready(), { type: "refreshed", page: { results: range(3, 7), has_more: true } });

    expect(ids(state.messages)).toEqual(ids(range(1, 7)));
    expect(state.incoming?.id).toBe(uuid(7));
    expect(state.hasOlder).toBe(true);
  });

  it("refrescar sin nada nuevo no anuncia nada", () => {
    const state = conversationReducer(ready(), { type: "refreshed", page: { results: range(1, 5), has_more: true } });

    expect(state.incoming).toBeNull();
  });

  it("lo nuevo que es propio no se anuncia", () => {
    const state = conversationReducer(ready(), {
      type: "refreshed",
      page: { results: [...range(1, 5), msg(6, { from_me: true })], has_more: true },
    });

    expect(state.incoming).toBeNull();
    expect(state.messages).toHaveLength(6);
  });

  it("si la última página sustituye a lo cargado, los anteriores los dice la página", () => {
    const state = conversationReducer(ready({ hasOlder: false }), {
      type: "refreshed",
      page: { results: range(40, 69), has_more: true },
    });

    expect(ids(state.messages)).toEqual(ids(range(40, 69)));
    expect(state.hasOlder).toBe(true);
  });

  it("refrescar antes de cargar no hace nada", () => {
    expect(conversationReducer(INITIAL_CONVERSATION, { type: "refreshed", page: { results: range(1, 3), has_more: false } })).toBe(
      INITIAL_CONVERSATION,
    );
  });

  it("cargar anteriores: empieza, antepone y termina; no anuncia nada", () => {
    let state = conversationReducer(ready({ messages: range(31, 60) }), { type: "olderStarted" });
    expect(state.loadingOlder).toBe(true);

    state = conversationReducer(state, { type: "olderLoaded", page: { results: range(1, 30), has_more: false } });

    expect(state.loadingOlder).toBe(false);
    expect(state.hasOlder).toBe(false);
    expect(ids(state.messages)).toEqual(ids(range(1, 60)));
    expect(state.incoming).toBeNull();
  });

  it("un fallo al cargar anteriores deja el historial y lo dice", () => {
    const started = conversationReducer(ready(), { type: "olderStarted" });
    const state = conversationReducer(started, { type: "olderFailed", failure: "network" });

    expect(state.loadingOlder).toBe(false);
    expect(state.olderFailure).toBe("network");
    expect(state.messages).toHaveLength(5);
    expect(conversationReducer(state, { type: "olderStarted" }).olderFailure).toBeNull();
  });

  it("el mensaje enviado se añade sin duplicarse con el aviso", () => {
    let state = conversationReducer(ready(), { type: "sent", message: msg(6, { from_me: true }) });
    state = conversationReducer(state, { type: "refreshed", page: { results: [...range(1, 5), msg(6, { from_me: true })], has_more: true } });

    expect(ids(state.messages)).toEqual(ids(range(1, 6)));
  });

  it("marcar leído guarda hasta dónde", () => {
    expect(conversationReducer(ready(), { type: "marked", upTo: uuid(5) }).markedUpTo).toBe(uuid(5));
  });
});

describe("conversationStatusText", () => {
  it("cargando", () => {
    expect(conversationStatusText(INITIAL_CONVERSATION)).toBe(es.messaging.conversation.loading);
  });

  it("error de carga", () => {
    const failed = conversationReducer(INITIAL_CONVERSATION, { type: "failed", failure: "server" });

    expect(conversationStatusText(failed)).toBe(es.messaging.conversation.errors.server);
  });

  it("anuncia el último mensaje recibido", () => {
    const state: ConversationState = {
      ...INITIAL_CONVERSATION,
      status: "ready",
      conversation,
      messages: [msg(1)],
      incoming: msg(1, { text: "Hola" }),
    };

    expect(conversationStatusText(state)).toBe("Nuevo mensaje del propietario: Hola");
  });

  it("anuncia la carga de anteriores y su fallo", () => {
    const base: ConversationState = { ...INITIAL_CONVERSATION, status: "ready", conversation, messages: [msg(1)] };

    expect(conversationStatusText({ ...base, loadingOlder: true })).toBe(es.messaging.conversation.loadingOlder);
    expect(conversationStatusText({ ...base, olderFailure: "network" })).toBe(es.messaging.conversation.errors.network);
  });

  it("sin novedades, vacío", () => {
    expect(conversationStatusText({ ...INITIAL_CONVERSATION, status: "ready", conversation, messages: [msg(1)] })).toBe("");
  });
});

describe("createReadMarker", () => {
  // Cada envío queda abierto hasta que el test lo resuelve
  function marker() {
    const sent: string[] = [];
    const settle: ((marked: boolean) => void)[] = [];
    const request = createReadMarker((upTo) => {
      sent.push(upTo);
      return new Promise<boolean>((resolve) => settle.push(resolve));
    });
    const finish = async (marked: boolean) => {
      settle.shift()?.(marked);
      await new Promise((resolve) => setTimeout(resolve, 0));
    };
    return { request, sent, finish };
  }

  it("sin nada en vuelo, marca al momento", () => {
    const { request, sent } = marker();
    request(uuid(5));
    expect(sent).toEqual([uuid(5)]);
  });

  it("un mensaje que llega con la marca en vuelo se marca al terminar la anterior", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    request(uuid(6));
    expect(sent).toEqual([uuid(5)]);

    await finish(true);

    expect(sent).toEqual([uuid(5), uuid(6)]);
  });

  it("de varios mensajes llegados en vuelo solo marca hasta el último", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    request(uuid(6));
    request(uuid(7));

    await finish(true);

    expect(sent).toEqual([uuid(5), uuid(7)]);
  });

  it("sin mensaje nuevo, al terminar no vuelve a marcar", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    request(uuid(5));

    await finish(true);

    expect(sent).toEqual([uuid(5)]);
  });

  it("si la marca falla no se repite sola, ni siquiera lo llegado mientras tanto", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    request(uuid(6));

    await finish(false);

    expect(sent).toEqual([uuid(5)]);
  });

  it("tras un fallo, la siguiente petición vuelve a marcar", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    await finish(false);

    request(uuid(6));

    expect(sent).toEqual([uuid(5), uuid(6)]);
  });

  it("una marca encadenada también retiene lo que llega durante ella", async () => {
    const { request, sent, finish } = marker();
    request(uuid(5));
    request(uuid(6));
    await finish(true);
    request(uuid(7));
    expect(sent).toEqual([uuid(5), uuid(6)]);

    await finish(true);

    expect(sent).toEqual([uuid(5), uuid(6), uuid(7)]);
  });
});
