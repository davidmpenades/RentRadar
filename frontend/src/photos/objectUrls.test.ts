import { describe, expect, it, vi } from "vitest";

import { createObjectUrlStore } from "./objectUrls";

function setup() {
  let next = 0;
  const create = vi.fn<(blob: Blob) => string>(() => `blob:${++next}`);
  const revoke = vi.fn<(url: string) => void>();
  return { store: createObjectUrlStore({ create, revoke }), create, revoke };
}

const blob = () => new Blob(["x"], { type: "image/jpeg" });

describe("createObjectUrlStore", () => {
  it("guarda una URL por clave", () => {
    const { store, revoke } = setup();

    expect(store.set("a", blob())).toBe("blob:1");
    expect(store.get("a")).toBe("blob:1");
    expect(store.get("b")).toBeUndefined();
    expect(revoke).not.toHaveBeenCalled();
  });

  it("al sustituir revoca la anterior", () => {
    const { store, revoke } = setup();
    store.set("a", blob());

    store.set("a", blob());

    expect(revoke.mock.calls).toEqual([["blob:1"]]);
    expect(store.get("a")).toBe("blob:2");
  });

  it("al soltar (cancelar o tras subir) revoca una sola vez", () => {
    const { store, revoke } = setup();
    store.set("a", blob());

    store.release("a");
    store.release("a");
    store.release("desconocida");

    expect(revoke.mock.calls).toEqual([["blob:1"]]);
    expect(store.get("a")).toBeUndefined();
  });

  it("al desmontar revoca todas las que quedan", () => {
    const { store, revoke } = setup();
    store.set("a", blob());
    store.set("b", blob());

    store.releaseAll();
    store.releaseAll();

    expect(revoke.mock.calls).toEqual([["blob:1"], ["blob:2"]]);
    expect(store.get("b")).toBeUndefined();
  });
});
