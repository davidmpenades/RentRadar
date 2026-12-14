import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import { bellAnnouncement, bellBadge, bellLabel, createCoalescer, INITIAL_UNREAD, unreadReducer } from "./unread";

describe("bellBadge", () => {
  it("no pinta nada con 0 ni con el contador desconocido", () => {
    expect(bellBadge(0)).toBeNull();
    expect(bellBadge(null)).toBeNull();
  });

  it("pinta el número hasta 9 y «9+» desde 10", () => {
    expect(bellBadge(1)).toBe("1");
    expect(bellBadge(9)).toBe("9");
    expect(bellBadge(10)).toBe("9+");
    expect(bellBadge(250)).toBe("9+");
  });
});

describe("bellLabel", () => {
  it("sin número dice solo «Mensajes»", () => {
    expect(bellLabel(null)).toBe(es.topBar.messages);
    expect(bellLabel(0)).toBe(es.topBar.messages);
  });

  it("con no leídos lleva el número real, también desde 10", () => {
    expect(bellLabel(1)).toBe("Mensajes: 1 conversación con mensajes sin leer");
    expect(bellLabel(3)).toBe("Mensajes: 3 conversaciones con mensajes sin leer");
    expect(bellLabel(12)).toBe("Mensajes: 12 conversaciones con mensajes sin leer");
  });
});

describe("bellAnnouncement", () => {
  it("no anuncia la primera carga ni lo que no cambia", () => {
    expect(bellAnnouncement(null, 3)).toBe("");
    expect(bellAnnouncement(null, 0)).toBe("");
    expect(bellAnnouncement(2, 2)).toBe("");
  });

  it("no anuncia un fallo del contador", () => {
    expect(bellAnnouncement(2, null)).toBe("");
  });

  it("anuncia el número nuevo cuando cambia", () => {
    expect(bellAnnouncement(0, 1)).toBe("Tienes mensajes sin leer en 1 conversación.");
    expect(bellAnnouncement(1, 4)).toBe("Tienes mensajes sin leer en 4 conversaciones.");
    expect(bellAnnouncement(12, 11)).toBe("Tienes mensajes sin leer en 11 conversaciones.");
  });

  it("anuncia que ya no queda nada sin leer", () => {
    expect(bellAnnouncement(3, 0)).toBe("No tienes conversaciones con mensajes sin leer.");
  });
});

describe("unreadReducer", () => {
  it("empieza sin número y sin anuncio", () => {
    expect(INITIAL_UNREAD).toEqual({ count: null, announcement: "" });
  });

  it("la primera carga fija el número sin anunciarlo", () => {
    expect(unreadReducer(INITIAL_UNREAD, { type: "loaded", count: 2 })).toEqual({ count: 2, announcement: "" });
  });

  it("un cambio posterior se anuncia y un repetido borra el anuncio anterior", () => {
    const first = unreadReducer(INITIAL_UNREAD, { type: "loaded", count: 2 });
    const changed = unreadReducer(first, { type: "loaded", count: 3 });
    expect(changed).toEqual({ count: 3, announcement: "Tienes mensajes sin leer en 3 conversaciones." });
    expect(unreadReducer(changed, { type: "loaded", count: 3 })).toEqual({ count: 3, announcement: "" });
  });

  it("un fallo quita el número y no anuncia nada; la carga siguiente es como una primera", () => {
    const loaded = unreadReducer(INITIAL_UNREAD, { type: "loaded", count: 2 });
    const failed = unreadReducer(loaded, { type: "failed" });
    expect(failed).toEqual({ count: null, announcement: "" });
    expect(unreadReducer(failed, { type: "loaded", count: 5 })).toEqual({ count: 5, announcement: "" });
  });

  it("al cerrarse la sesión se olvida todo", () => {
    const loaded = unreadReducer(INITIAL_UNREAD, { type: "loaded", count: 2 });
    expect(unreadReducer(loaded, { type: "reset" })).toEqual(INITIAL_UNREAD);
  });
});

// Una ejecución que solo termina cuando el test la deja
function controlledRun() {
  const pending: (() => void)[] = [];
  let started = 0;
  const run = () => {
    started += 1;
    return new Promise<void>((resolve) => pending.push(resolve));
  };
  const finish = async () => {
    pending.shift()?.();
    // Deja que el coalescer vea el final y arranque la pendiente
    await Promise.resolve();
    await Promise.resolve();
  };
  return { run, finish, started: () => started, inFlight: () => pending.length };
}

describe("createCoalescer", () => {
  it("la primera petición arranca enseguida", () => {
    const control = controlledRun();
    const trigger = createCoalescer(control.run);
    trigger();
    expect(control.started()).toBe(1);
  });

  it("las que llegan con una en curso se agrupan en una sola pendiente", async () => {
    const control = controlledRun();
    const trigger = createCoalescer(control.run);
    trigger();
    trigger();
    trigger();
    trigger();
    expect(control.started()).toBe(1);
    expect(control.inFlight()).toBe(1);

    await control.finish();
    expect(control.started()).toBe(2);

    await control.finish();
    expect(control.started()).toBe(2);
    expect(control.inFlight()).toBe(0);
  });

  it("sin pendientes, la siguiente vuelve a arrancar enseguida", async () => {
    const control = controlledRun();
    const trigger = createCoalescer(control.run);
    trigger();
    await control.finish();
    trigger();
    expect(control.started()).toBe(2);
  });

  it("una ejecución que falla no bloquea las siguientes", async () => {
    let calls = 0;
    const trigger = createCoalescer(async () => {
      calls += 1;
      throw new Error("fallo del código");
    });
    // La señal del fallo la recoge quien llama a la función de arranque
    await expect(trigger()).rejects.toThrow("fallo del código");
    await expect(trigger()).rejects.toThrow("fallo del código");
    expect(calls).toBe(2);
  });
});
