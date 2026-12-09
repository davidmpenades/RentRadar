import { describe, expect, it } from "vitest";

import { createSearchHandoff, launchSearch } from "./searchHandoff";

const search = { text: "kayak", category: "kayak", place: null };

// Un navegador de mentira: navegar cambia la ruta y se apunta cada llamada
function fakeNavigator(path: string) {
  const state = { path, navigations: [] as string[] };
  return {
    state,
    navigator: {
      getPath: () => state.path,
      navigate: (next: string) => {
        state.navigations.push(next);
        state.path = next;
      },
    },
  };
}

describe("createSearchHandoff", () => {
  it("sin entrega no hay nada que leer", () => {
    expect(createSearchHandoff().peek()).toBeNull();
  });

  it("dos lecturas antes de consumir dan lo mismo (StrictMode lee dos veces)", () => {
    const handoff = createSearchHandoff();
    handoff.offer(search);
    const first = handoff.peek();
    const second = handoff.peek();
    expect(first).not.toBeNull();
    expect(second).toEqual(first);
    expect(first?.search).toBe(search);
  });

  it("consumir con el id borra la entrega y repetirlo no hace nada", () => {
    const handoff = createSearchHandoff();
    handoff.offer(search);
    const id = handoff.peek()!.id;
    handoff.consume(id);
    expect(handoff.peek()).toBeNull();
    expect(() => handoff.consume(id)).not.toThrow();
    expect(handoff.peek()).toBeNull();
  });

  it("consumo por id: un id viejo no borra una entrega nueva", () => {
    const handoff = createSearchHandoff();
    handoff.offer({ text: "primera" });
    const oldId = handoff.peek()!.id;
    handoff.offer({ text: "segunda" });
    handoff.consume(oldId);
    expect(handoff.peek()?.search).toEqual({ text: "segunda" });
  });

  it("cada entrega lleva un id distinto, y la nueva sustituye a la pendiente", () => {
    const handoff = createSearchHandoff();
    handoff.offer("a");
    const first = handoff.peek()!;
    handoff.offer("b");
    const second = handoff.peek()!;
    expect(second.id).not.toBe(first.id);
    expect(second.search).toBe("b");
  });
});

describe("launchSearch", () => {
  it("desde la raíz ofrece la búsqueda y navega a /map", () => {
    const handoff = createSearchHandoff();
    const { navigator, state } = fakeNavigator("/");
    launchSearch({ handoff, navigator }, search);
    expect(handoff.peek()?.search).toBe(search);
    expect(state.navigations).toEqual(["/map"]);
  });

  it("doble envío: una sola entrega y una sola navegación", () => {
    const handoff = createSearchHandoff();
    const { navigator, state } = fakeNavigator("/");
    launchSearch({ handoff, navigator }, search);
    const firstId = handoff.peek()!.id;
    // La segunda pulsación llega ya en /map
    launchSearch({ handoff, navigator }, { text: "otra" });
    expect(state.navigations).toEqual(["/map"]);
    expect(handoff.peek()).toEqual({ id: firstId, search });
  });

  it("desde otra ruta no ofrece nada ni navega", () => {
    const handoff = createSearchHandoff();
    const { navigator, state } = fakeNavigator("/map");
    launchSearch({ handoff, navigator }, search);
    expect(handoff.peek()).toBeNull();
    expect(state.navigations).toEqual([]);
  });
});
