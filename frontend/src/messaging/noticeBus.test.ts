import { describe, expect, it } from "vitest";

import { createNoticeBus } from "./noticeBus";

describe("createNoticeBus", () => {
  it("avisa a todos los suscriptores", () => {
    const bus = createNoticeBus();
    const calls: string[] = [];
    bus.subscribe(() => calls.push("a"));
    bus.subscribe(() => calls.push("b"));

    bus.publish();

    expect(calls).toEqual(["a", "b"]);
  });

  it("deja de avisar a quien se da de baja", () => {
    const bus = createNoticeBus();
    const calls: string[] = [];
    const unsubscribe = bus.subscribe(() => calls.push("a"));
    bus.subscribe(() => calls.push("b"));

    unsubscribe();
    bus.publish();

    expect(calls).toEqual(["b"]);
  });

  it("no lleva ningún dato del aviso: solo avisa", () => {
    const bus = createNoticeBus();
    const received: unknown[][] = [];
    bus.subscribe((...args: unknown[]) => received.push(args));

    bus.publish();

    expect(received).toEqual([[]]);
  });
});
