import { describe, expect, it } from "vitest";

import { createEchoFilter, createPacer } from "./refreshPolicy";

// Reloj y temporizadores de mentira: el tiempo solo avanza cuando el test lo dice
function fakeClock() {
  let time = 1_000;
  let nextHandle = 1;
  const timers = new Map<number, { at: number; callback: () => void }>();
  return {
    now: () => time,
    setTimer: (callback: () => void, ms: number) => {
      const handle = nextHandle++;
      timers.set(handle, { at: time + ms, callback });
      return handle;
    },
    clearTimer: (handle: number) => {
      timers.delete(handle);
    },
    advance(ms: number) {
      const target = time + ms;
      for (;;) {
        const due = [...timers.entries()].filter(([, timer]) => timer.at <= target).sort((a, b) => a[1].at - b[1].at)[0];
        if (!due) break;
        timers.delete(due[0]);
        time = due[1].at;
        due[1].callback();
      }
      time = target;
    },
    pending: () => timers.size,
  };
}

describe("createPacer", () => {
  it("el primer aviso lanza la petición al momento", () => {
    const clock = fakeClock();
    let fired = 0;
    const pacer = createPacer(() => (fired += 1), 3_000, clock);

    pacer.request();

    expect(fired).toBe(1);
  });

  it("una ráfaga dentro de la ventana da una inmediata y una final al cumplirse el intervalo", () => {
    const clock = fakeClock();
    let fired = 0;
    const pacer = createPacer(() => (fired += 1), 3_000, clock);

    pacer.request();
    for (let index = 0; index < 18; index += 1) {
      clock.advance(100);
      pacer.request();
    }
    expect(fired).toBe(1);

    clock.advance(1_199);
    expect(fired).toBe(1);
    clock.advance(1);
    expect(fired).toBe(2);

    clock.advance(10_000);
    expect(fired).toBe(2);
  });

  it("sin avisos no hay petición", () => {
    const clock = fakeClock();
    let fired = 0;
    createPacer(() => (fired += 1), 3_000, clock);

    clock.advance(60_000);

    expect(fired).toBe(0);
  });

  it("un aviso pasada la ventana vuelve a lanzar al momento", () => {
    const clock = fakeClock();
    let fired = 0;
    const pacer = createPacer(() => (fired += 1), 3_000, clock);
    pacer.request();

    clock.advance(3_000);
    pacer.request();

    expect(fired).toBe(2);
  });

  it("una ráfaga que dura más que la ventana lanza como mucho una por intervalo", () => {
    const clock = fakeClock();
    let fired = 0;
    const pacer = createPacer(() => (fired += 1), 3_000, clock);

    for (let index = 0; index < 60; index += 1) {
      pacer.request();
      clock.advance(500);
    }

    // 30 s de avisos continuos: una en el instante 0 y una cada 3 s
    expect(fired).toBeLessThanOrEqual(11);
    expect(fired).toBeGreaterThanOrEqual(10);
  });

  it("al cancelar se descarta la final y no se lanza nada más", () => {
    const clock = fakeClock();
    let fired = 0;
    const pacer = createPacer(() => (fired += 1), 3_000, clock);
    pacer.request();
    pacer.request();

    pacer.cancel();
    clock.advance(10_000);
    pacer.request();
    clock.advance(10_000);

    expect(fired).toBe(1);
    expect(clock.pending()).toBe(0);
  });
});

describe("createEchoFilter", () => {
  const conversation = "00000000-0000-4000-8000-000000000001";
  const other = "00000000-0000-4000-8000-000000000002";
  const ttl = 5_000;
  const setup = () => {
    const clock = fakeClock();
    return { clock, filter: createEchoFilter(clock.now, ttl) };
  };

  it("sin marca propia ningún aviso es un eco", () => {
    const { filter } = setup();
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(false);
  });

  it("el aviso de la misma conversación con el mismo contador que devolvió la marca es un eco", () => {
    const { filter } = setup();
    filter.expect(conversation, 2);
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(true);
  });

  it("el eco se consume una sola vez", () => {
    const { filter } = setup();
    filter.expect(conversation, 2);
    filter.consume({ conversationId: conversation, unreadConversations: 2 });
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(false);
  });

  it("un mensaje nuevo en la conversación que se marca trae otro contador y no se ignora", () => {
    const { filter } = setup();
    filter.expect(conversation, 2);

    expect(filter.consume({ conversationId: conversation, unreadConversations: 3 })).toBe(false);
    // El eco de verdad sigue esperándose
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(true);
  });

  it("un aviso de otra conversación no se ignora aunque el contador coincida", () => {
    const { filter } = setup();
    filter.expect(conversation, 2);

    expect(filter.consume({ conversationId: other, unreadConversations: 2 })).toBe(false);
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(true);
  });

  it("caduca: pasado el tiempo el aviso ya no es un eco", () => {
    const { clock, filter } = setup();
    filter.expect(conversation, 2);

    clock.advance(ttl + 1);

    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(false);
  });

  it("cada conversación guarda su propia espera", () => {
    const { filter } = setup();
    filter.expect(conversation, 2);
    filter.expect(other, 1);

    expect(filter.consume({ conversationId: other, unreadConversations: 1 })).toBe(true);
    expect(filter.consume({ conversationId: conversation, unreadConversations: 2 })).toBe(true);
  });
});
