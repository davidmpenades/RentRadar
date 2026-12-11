import { describe, expect, it } from "vitest";

import { createSingleClick, SINGLE_CLICK_DELAY_MS } from "./singleClick";

// Reloj a mano: el temporizador solo vence con advance
function setup() {
  let now = 0;
  let nextHandle = 1;
  const timers = new Map<number, { dueAt: number; callback: () => void }>();
  const singles: string[] = [];
  const click = createSingleClick<number, string>({
    delayMs: SINGLE_CLICK_DELAY_MS,
    setTimer: (callback, ms) => {
      timers.set(nextHandle, { dueAt: now + ms, callback });
      return nextHandle++;
    },
    clearTimer: (handle) => timers.delete(handle),
    onSingle: (point) => singles.push(point),
  });
  const advance = (ms: number) => {
    now += ms;
    for (const [handle, timer] of [...timers]) {
      if (timer.dueAt <= now) {
        timers.delete(handle);
        timer.callback();
      }
    }
  };
  return { click, advance, singles, pending: () => timers.size };
}

describe("createSingleClick", () => {
  it("atiende un clic sencillo cuando pasa la espera, no antes", () => {
    const { click, advance, singles } = setup();
    click.click("a");
    advance(SINGLE_CLICK_DELAY_MS - 1);
    expect(singles).toEqual([]);
    advance(1);
    expect(singles).toEqual(["a"]);
  });

  // Rojo si: el primer clic de un doble clic abre el bien antes de que llegue el segundo
  it("un segundo clic dentro de la espera anula el primero y no atiende ninguno", () => {
    const { click, advance, singles, pending } = setup();
    click.click("a");
    advance(100);
    click.click("a");
    expect(pending()).toBe(0);
    advance(SINGLE_CLICK_DELAY_MS * 2);
    expect(singles).toEqual([]);
  });

  it("tras un doble clic, el clic sencillo siguiente se atiende", () => {
    const { click, advance, singles } = setup();
    click.click("a");
    click.click("a");
    advance(1000);
    click.click("b");
    advance(SINGLE_CLICK_DELAY_MS);
    expect(singles).toEqual(["b"]);
  });

  it("dos clics separados por más que la espera son dos clics sencillos", () => {
    const { click, advance, singles } = setup();
    click.click("a");
    advance(SINGLE_CLICK_DELAY_MS);
    click.click("b");
    advance(SINGLE_CLICK_DELAY_MS);
    expect(singles).toEqual(["a", "b"]);
  });

  it("cancel descarta el clic pendiente y es idempotente", () => {
    const { click, advance, singles, pending } = setup();
    click.click("a");
    click.cancel();
    click.cancel();
    expect(pending()).toBe(0);
    advance(SINGLE_CLICK_DELAY_MS);
    expect(singles).toEqual([]);
  });
});
