import { describe, expect, it } from "vitest";

import {
  createRealtimeClient,
  noticeSchema,
  parseNotice,
  realtimeUrl,
  type RealtimeSocket,
  type RealtimeStatus,
} from "./realtimeClient";

const URL = "ws://localhost:5173/ws/messaging/";
const CONVERSATION = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";

class FakeSocket implements RealtimeSocket {
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  closedWith: number | null = null;
  constructor(readonly url: string) {}
  close(code?: number): void {
    this.closedWith = code ?? 1005;
  }
  open(): void {
    this.onopen?.({} as Event);
  }
  receive(data: unknown): void {
    this.onmessage?.({ data } as MessageEvent);
  }
  closeFromServer(code: number): void {
    this.onclose?.({ code } as CloseEvent);
  }
}

// Reloj a mano: los temporizadores pendientes se ven y solo vencen con advance
function createFakeClock() {
  let now = 0;
  let nextHandle = 1;
  const timers = new Map<number, { dueAt: number; callback: () => void }>();
  return {
    setTimer(callback: () => void, ms: number): number {
      const handle = nextHandle++;
      timers.set(handle, { dueAt: now + ms, callback });
      return handle;
    },
    clearTimer(handle: number): void {
      timers.delete(handle);
    },
    advance(ms: number): void {
      const target = now + ms;
      for (;;) {
        const due = [...timers.entries()]
          .filter(([, timer]) => timer.dueAt <= target)
          .sort(([, a], [, b]) => a.dueAt - b.dueAt)[0];
        if (!due) break;
        const [handle, timer] = due;
        timers.delete(handle);
        now = timer.dueAt;
        timer.callback();
      }
      now = target;
    },
    get pending(): number {
      return timers.size;
    },
  };
}

type Setup = { random?: number; hidden?: boolean; online?: boolean };

function setup({ random = 0.9999, hidden = false, online = true }: Setup = {}) {
  const clock = createFakeClock();
  const sockets: FakeSocket[] = [];
  const state = { hidden, online, random };
  const events: string[] = [];
  const notices: { conversationId: string; unreadConversations: number }[] = [];
  const statuses: RealtimeStatus[] = [];
  const rejections: number[] = [];
  let reconnected = 0;
  const client = createRealtimeClient({
    url: URL,
    createSocket: (url) => {
      const socket = new FakeSocket(url);
      sockets.push(socket);
      return socket;
    },
    setTimer: clock.setTimer,
    clearTimer: clock.clearTimer,
    random: () => state.random,
    isHidden: () => state.hidden,
    isOnline: () => state.online,
    onNotice: (notice) => notices.push(notice),
    onStatus: (status) => {
      statuses.push(status);
      events.push(`status:${status}`);
    },
    onRejected: (code) => rejections.push(code),
    onReconnected: () => {
      reconnected += 1;
      events.push("reconnected");
    },
  });
  return {
    client,
    clock,
    sockets,
    state,
    events,
    notices,
    statuses,
    rejections,
    get reconnected() {
      return reconnected;
    },
    get last(): FakeSocket {
      const socket = sockets[sockets.length - 1];
      if (socket === undefined) throw new Error("No se ha creado ningún socket");
      return socket;
    },
  };
}

function validNotice(overrides: Record<string, unknown> = {}) {
  return { type: "conversation.changed", conversation_id: CONVERSATION, unread_conversations: 3, ...overrides };
}

describe("realtimeUrl", () => {
  it("usa ws: con una página http y la dirección de la página", () => {
    expect(realtimeUrl({ protocol: "http:", host: "localhost:5173" })).toBe("ws://localhost:5173/ws/messaging/");
  });

  it("usa wss: con una página https", () => {
    expect(realtimeUrl({ protocol: "https:", host: "rentradar.example" })).toBe(
      "wss://rentradar.example/ws/messaging/",
    );
  });
});

describe("parseNotice", () => {
  it("acepta el aviso con sus tres claves", () => {
    expect(parseNotice(JSON.stringify(validNotice()))).toEqual({
      conversationId: CONVERSATION,
      unreadConversations: 3,
    });
  });

  it.each([
    ["sin JSON", "no es json"],
    ["texto vacío", ""],
    ["un número", "3"],
    ["null", "null"],
    ["una lista", "[]"],
    ["otro tipo", JSON.stringify(validNotice({ type: "message.created" }))],
    ["con texto de más", JSON.stringify(validNotice({ text: "hola" }))],
    ["con remitente de más", JSON.stringify(validNotice({ sender_id: 3 }))],
    ["sin contador", JSON.stringify({ type: "conversation.changed", conversation_id: CONVERSATION })],
    ["sin conversación", JSON.stringify({ type: "conversation.changed", unread_conversations: 1 })],
    ["conversación que no es un UUID", JSON.stringify(validNotice({ conversation_id: "abc" }))],
    ["conversación en mayúsculas", JSON.stringify(validNotice({ conversation_id: CONVERSATION.toUpperCase() }))],
    ["contador negativo", JSON.stringify(validNotice({ unread_conversations: -1 }))],
    ["contador fraccionario", JSON.stringify(validNotice({ unread_conversations: 1.5 }))],
    ["contador como texto", JSON.stringify(validNotice({ unread_conversations: "3" }))],
    ["demasiado largo", JSON.stringify(validNotice({ conversation_id: "a".repeat(5000) }))],
  ])("ignora un aviso inválido: %s", (_label, data) => {
    expect(parseNotice(data)).toBeNull();
  });

  it.each([new ArrayBuffer(8), new Blob(["x"]), 3, undefined, null, {}])(
    "ignora una trama que no es texto: %j",
    (data) => {
      expect(parseNotice(data)).toBeNull();
    },
  );

  it("el esquema es estricto", () => {
    expect(noticeSchema.safeParse(validNotice({ extra: 1 })).success).toBe(false);
  });
});

describe("createRealtimeClient: arranque y avisos", () => {
  it("abre un solo socket con la dirección dada, por mucho que se arranque", () => {
    const t = setup();
    t.client.start();
    t.client.start();
    expect(t.sockets).toHaveLength(1);
    expect(t.sockets[0]?.url).toBe(URL);
    expect(t.client.getStatus()).toBe("connecting");
  });

  it("al abrir pasa a open y no pide recarga la primera vez", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    expect(t.client.getStatus()).toBe("open");
    expect(t.statuses).toEqual(["open"]);
    expect(t.reconnected).toBe(0);
  });

  it("entrega el aviso válido y descarta los inválidos sin cambiar el estado", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.last.receive(JSON.stringify(validNotice()));
    t.last.receive("no es json");
    t.last.receive(JSON.stringify(validNotice({ text: "hola" })));
    t.last.receive(new ArrayBuffer(4));
    t.last.receive(JSON.stringify(validNotice({ unread_conversations: 0 })));
    expect(t.notices).toEqual([
      { conversationId: CONVERSATION, unreadConversations: 3 },
      { conversationId: CONVERSATION, unreadConversations: 0 },
    ]);
    expect(t.client.getStatus()).toBe("open");
    expect(t.last.closedWith).toBeNull();
  });

  it("un error del socket no cambia nada: el cierre es lo que cuenta", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.last.onerror?.({} as Event);
    expect(t.client.getStatus()).toBe("open");
    expect(t.statuses).toEqual(["open"]);
  });
});

describe("createRealtimeClient: caída y reconexión", () => {
  it("tras una caída avisa y reconecta tras una espera aleatoria que crece", () => {
    const t = setup({ random: 0.9999 });
    t.client.start();
    t.last.open();
    t.last.closeFromServer(1006);
    expect(t.statuses).toEqual(["open", "down"]);
    expect(t.sockets).toHaveLength(1);

    t.clock.advance(998);
    expect(t.sockets).toHaveLength(1);
    t.clock.advance(1);
    expect(t.sockets).toHaveLength(2);

    t.last.closeFromServer(1006);
    t.clock.advance(1_998);
    expect(t.sockets).toHaveLength(2);
    t.clock.advance(1);
    expect(t.sockets).toHaveLength(3);
    // Sigue siendo down: el aviso no parpadea entre intentos
    expect(t.statuses).toEqual(["open", "down"]);
  });

  it("la variación es total: con 0 reconecta enseguida y la espera sale del azar", () => {
    const t = setup({ random: 0 });
    t.client.start();
    t.last.closeFromServer(1006);
    t.clock.advance(0);
    expect(t.sockets).toHaveLength(2);
  });

  it("la espera nunca pasa de 30 s", () => {
    const t = setup({ random: 0.9999 });
    t.client.start();
    for (let index = 0; index < 12; index++) {
      t.last.closeFromServer(1006);
      t.clock.advance(29_999);
      expect(t.sockets).toHaveLength(index + 2);
    }
  });

  it("al reconectar retira el aviso y pide la recarga una sola vez", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.last.closeFromServer(1006);
    t.clock.advance(1_000);
    t.last.open();
    expect(t.events).toEqual(["status:open", "status:down", "status:open", "reconnected"]);
    t.last.closeFromServer(1001);
    t.clock.advance(2_000);
    t.last.open();
    expect(t.reconnected).toBe(2);
  });

  it("si la primera conexión nunca llegó a abrir, abrir después también pide la recarga", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(1006);
    t.clock.advance(1_000);
    t.last.open();
    expect(t.reconnected).toBe(1);
  });

  it("una conexión abierta 10 s reinicia el contador; una más corta no", () => {
    const t = setup({ random: 0.9999 });
    t.client.start();
    t.last.closeFromServer(1006);
    t.clock.advance(999);
    t.last.closeFromServer(1006);
    t.clock.advance(1_999);
    expect(t.sockets).toHaveLength(3);

    t.last.open();
    t.clock.advance(9_999);
    t.last.closeFromServer(1006);
    // Tercer intento: techo de 4 s, sin reiniciar
    t.clock.advance(3_998);
    expect(t.sockets).toHaveLength(3);
    t.clock.advance(1);
    expect(t.sockets).toHaveLength(4);

    t.last.open();
    t.clock.advance(10_000);
    t.last.closeFromServer(1006);
    // Reiniciado: techo de 1 s
    t.clock.advance(999);
    expect(t.sockets).toHaveLength(5);
  });

  it("la vida máxima (4000) reconecta enseguida, sin avisar de caída y pidiendo la recarga", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.last.closeFromServer(4000);
    expect(t.sockets).toHaveLength(2);
    expect(t.statuses).toEqual(["open"]);
    t.last.open();
    expect(t.reconnected).toBe(1);
  });

  it("la vida máxima reinicia la espera aunque hubiera intentos fallidos", () => {
    const t = setup({ random: 0.9999 });
    t.client.start();
    t.last.closeFromServer(1006);
    t.clock.advance(999);
    t.last.closeFromServer(1006);
    t.clock.advance(1_999);
    t.last.closeFromServer(4000);
    expect(t.sockets).toHaveLength(4);
    t.last.closeFromServer(1006);
    t.clock.advance(999);
    expect(t.sockets).toHaveLength(5);
  });
});

describe("createRealtimeClient: rechazos del servidor", () => {
  it.each([4400, 4401, 4403, 4429, 4450])("con %i no reintenta, pasa a rejected y lo cuenta", (code) => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.last.closeFromServer(code);
    expect(t.client.getStatus()).toBe("rejected");
    expect(t.statuses).toEqual(["open", "rejected"]);
    expect(t.rejections).toEqual([code]);
    expect(t.clock.pending).toBe(0);
    t.clock.advance(120_000);
    expect(t.sockets).toHaveLength(1);
  });

  it("un rechazo antes de abrir (aceptar y cerrar) tampoco reintenta", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(4401);
    t.clock.advance(120_000);
    expect(t.sockets).toHaveLength(1);
    expect(t.client.getStatus()).toBe("rejected");
  });

  it("ni la visibilidad ni la red reviven un canal rechazado", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(4403);
    t.client.visibilityChanged();
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(1);
  });

  it("start de nuevo tras un rechazo abre otro socket", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(4401);
    t.client.start();
    expect(t.sockets).toHaveLength(2);
    expect(t.client.getStatus()).toBe("connecting");
  });
});

describe("createRealtimeClient: pestaña oculta y red", () => {
  it("con la pestaña oculta no programa ningún intento hasta verse", () => {
    const t = setup({ hidden: true });
    t.client.start();
    t.last.closeFromServer(1006);
    expect(t.statuses).toEqual(["down"]);
    expect(t.clock.pending).toBe(0);
    t.clock.advance(600_000);
    expect(t.sockets).toHaveLength(1);

    t.state.hidden = false;
    t.client.visibilityChanged();
    expect(t.sockets).toHaveLength(2);
  });

  it("si se oculta con un intento pendiente, lo cancela", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(1006);
    expect(t.clock.pending).toBe(1);
    t.state.hidden = true;
    t.client.visibilityChanged();
    expect(t.clock.pending).toBe(0);
    t.clock.advance(600_000);
    expect(t.sockets).toHaveLength(1);
    t.state.hidden = false;
    t.client.visibilityChanged();
    expect(t.sockets).toHaveLength(2);
  });

  it("volver a verse con el canal abierto no abre otro socket", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.client.visibilityChanged();
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(1);
  });

  it("volver a verse con un intento en marcha no abre otro socket", () => {
    const t = setup();
    t.client.start();
    t.client.visibilityChanged();
    expect(t.sockets).toHaveLength(1);
  });

  it("sin red no intenta nada y el evento online reconecta al instante", () => {
    const t = setup({ online: false });
    t.client.start();
    t.last.closeFromServer(1006);
    expect(t.clock.pending).toBe(0);
    t.clock.advance(600_000);
    expect(t.sockets).toHaveLength(1);

    t.state.online = true;
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(2);
  });

  it("online con la pestaña oculta no conecta", () => {
    const t = setup({ online: false, hidden: true });
    t.client.start();
    t.last.closeFromServer(1006);
    t.state.online = true;
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(1);
  });

  it("si la espera vence sin red, no conecta y espera al evento online", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(1006);
    t.state.online = false;
    t.clock.advance(60_000);
    expect(t.sockets).toHaveLength(1);
    t.state.online = true;
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(2);
  });

  it("online en mitad de una espera conecta y no deja el temporizador vivo", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(1006);
    t.client.networkOnline();
    expect(t.sockets).toHaveLength(2);
    expect(t.clock.pending).toBe(0);
  });
});

describe("createRealtimeClient: stop", () => {
  it("cierra con 1000, pasa a off y no reintenta", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    const socket = t.last;
    t.client.stop();
    expect(socket.closedWith).toBe(1000);
    expect(t.client.getStatus()).toBe("off");
    expect(t.statuses).toEqual(["open", "off"]);
    // El cierre que sigue a close() no reabre nada
    socket.closeFromServer(1000);
    t.clock.advance(600_000);
    expect(t.sockets).toHaveLength(1);
  });

  it("cancela el intento pendiente y la cuenta de estabilidad", () => {
    const t = setup();
    t.client.start();
    t.last.closeFromServer(1006);
    t.client.stop();
    expect(t.clock.pending).toBe(0);
    t.clock.advance(600_000);
    expect(t.sockets).toHaveLength(1);
  });

  it("deja de entregar avisos tras parar", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    const socket = t.last;
    t.client.stop();
    socket.receive(JSON.stringify(validNotice()));
    expect(t.notices).toEqual([]);
  });

  it("sin arrancar no hace nada ni avisa", () => {
    const t = setup();
    t.client.stop();
    expect(t.statuses).toEqual([]);
  });

  it("start tras stop vuelve a conectar, sin recarga si no hubo caída", () => {
    const t = setup();
    t.client.start();
    t.last.open();
    t.client.stop();
    t.client.start();
    t.last.open();
    expect(t.sockets).toHaveLength(2);
    expect(t.statuses).toEqual(["open", "off", "open"]);
    expect(t.reconnected).toBe(0);
  });

  it("ignora los eventos de un socket que ya no es el actual", () => {
    const t = setup();
    t.client.start();
    const first = t.last;
    first.closeFromServer(1006);
    t.clock.advance(1_000);
    const second = t.last;
    second.open();
    first.closeFromServer(4401);
    first.receive(JSON.stringify(validNotice()));
    expect(t.client.getStatus()).toBe("open");
    expect(t.rejections).toEqual([]);
    expect(t.notices).toEqual([]);
  });
});
