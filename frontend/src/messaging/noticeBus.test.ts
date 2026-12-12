import { describe, expect, it } from "vitest";

import { createNoticeBus, type BusEvent } from "./noticeBus";

const notice: BusEvent = { kind: "notice", notice: { conversationId: "c1", unreadConversations: 2 } };

describe("createNoticeBus", () => {
  it("avisa a todos los suscriptores", () => {
    const bus = createNoticeBus();
    const calls: string[] = [];
    bus.subscribe(() => calls.push("a"));
    bus.subscribe(() => calls.push("b"));

    bus.publish(notice);

    expect(calls).toEqual(["a", "b"]);
  });

  it("deja de avisar a quien se da de baja", () => {
    const bus = createNoticeBus();
    const calls: string[] = [];
    const unsubscribe = bus.subscribe(() => calls.push("a"));
    bus.subscribe(() => calls.push("b"));

    unsubscribe();
    bus.publish(notice);

    expect(calls).toEqual(["b"]);
  });

  it("entrega el aviso tal cual, con la conversación y el contador", () => {
    const bus = createNoticeBus();
    const received: BusEvent[] = [];
    bus.subscribe((event) => received.push(event));

    bus.publish(notice);
    bus.publish({ kind: "reconnected" });
    bus.publish({ kind: "read", conversationId: "c1" });

    expect(received).toEqual([
      { kind: "notice", notice: { conversationId: "c1", unreadConversations: 2 } },
      { kind: "reconnected" },
      { kind: "read", conversationId: "c1" },
    ]);
  });
});
