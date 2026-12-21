import { describe, expect, it } from "vitest";

import type { PhotoFailure } from "../api/assetPhotos";
import {
  coverId,
  initialQueue,
  MAX_PHOTOS_PER_ASSET,
  nextToUpload,
  queueReducer,
  remainingSlots,
  type QueueAction,
  type QueueState,
} from "./uploadQueue";

const FAILURE: PhotoFailure = { code: "file_corrupt" };

function run(actions: QueueAction[], from: QueueState = initialQueue): QueueState {
  return actions.reduce(queueReducer, from);
}

const add = (ids: string[], serverPhotos = 0): QueueAction => ({ type: "add", ids, serverPhotos });

function statuses(state: QueueState): Record<string, string> {
  return Object.fromEntries(state.items.map((item) => [item.id, item.status]));
}

describe("añadir", () => {
  it("las fotos entran en cola en el orden elegido", () => {
    const state = run([add(["a", "b", "c"])]);

    expect(state.items.map((item) => item.id)).toEqual(["a", "b", "c"]);
    expect(statuses(state)).toEqual({ a: "queued", b: "queued", c: "queued" });
  });

  it("un id no entra dos veces, ni en la misma selección ni en otra", () => {
    const state = run([add(["a", "a", "b"]), add(["b", "c"])]);

    expect(state.items.map((item) => item.id)).toEqual(["a", "b", "c"]);
  });

  it("un id ya subido tampoco vuelve a entrar", () => {
    const state = run([add(["a"]), { type: "start", id: "a" }, { type: "uploaded", id: "a" }, add(["a"], 1)]);

    expect(state.items).toHaveLength(1);
  });

  it("solo entran las que caben en el cupo y se descartan las últimas", () => {
    const ids = Array.from({ length: 12 }, (_value, index) => `p${index}`);

    const state = run([add(ids, 3)]);

    expect(state.items.map((item) => item.id)).toEqual(ids.slice(0, MAX_PHOTOS_PER_ASSET - 3));
  });

  it("sin cupo no entra ninguna", () => {
    const state = run([add(["a"], MAX_PHOTOS_PER_ASSET)]);

    expect(state.items).toEqual([]);
  });

  it("ya con la cola llena no entran más", () => {
    const state = run([add(["a", "b", "c"], 7), add(["d"], 7)]);

    expect(state.items.map((item) => item.id)).toEqual(["a", "b", "c"]);
  });
});

describe("cupo", () => {
  it("es 10 menos las fotos del servidor y las de la cola", () => {
    const state = run([add(["a", "b"])]);

    expect(remainingSlots(initialQueue, 0)).toBe(10);
    expect(remainingSlots(initialQueue, 4)).toBe(6);
    expect(remainingSlots(state, 4)).toBe(4);
  });

  it("cuentan las que esperan, las que suben, las fallidas y las de respuesta perdida", () => {
    const state = run([
      add(["uploaded", "failed", "unknown", "uploading", "queued"]),
      { type: "start", id: "uploaded" },
      { type: "uploaded", id: "uploaded" },
      { type: "start", id: "failed" },
      { type: "failed", id: "failed", failure: FAILURE },
      { type: "start", id: "unknown" },
      { type: "lost", id: "unknown" },
      { type: "start", id: "uploading" },
    ]);

    expect(statuses(state)).toEqual({
      uploaded: "uploaded",
      failed: "failed",
      unknown: "unknown",
      uploading: "uploading",
      queued: "queued",
    });
    expect(remainingSlots(state, 0)).toBe(6);
  });

  it("una foto subida ya no cuenta: está en las del servidor", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "a" }, { type: "uploaded", id: "a" }]);

    expect(remainingSlots(state, 1)).toBe(8);
  });

  it("nunca es negativo", () => {
    expect(remainingSlots(initialQueue, 14)).toBe(0);
  });
});

describe("subir de una en una y en orden", () => {
  it("la siguiente es la primera en cola", () => {
    expect(nextToUpload(run([add(["a", "b"])]))).toBe("a");
    expect(nextToUpload(initialQueue)).toBeNull();
  });

  it("con una subiendo no hay siguiente", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "a" }]);

    expect(nextToUpload(state)).toBeNull();
  });

  it("empezar solo admite la siguiente: no se salta el orden", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "b" }]);

    expect(statuses(state)).toEqual({ a: "queued", b: "queued" });
  });

  it("no empieza una segunda subida mientras hay una en curso", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "a" }, { type: "start", id: "b" }]);

    expect(statuses(state)).toEqual({ a: "uploading", b: "queued" });
  });

  it("al acabar una, la siguiente es la que sigue", () => {
    const state = run([add(["a", "b", "c"]), { type: "start", id: "a" }, { type: "uploaded", id: "a" }]);

    expect(nextToUpload(state)).toBe("b");
    expect(statuses(state)).toEqual({ a: "uploaded", b: "queued", c: "queued" });
  });

  it("un id desconocido no cambia nada", () => {
    const state = run([add(["a"])]);

    expect(queueReducer(state, { type: "start", id: "x" })).toBe(state);
    expect(queueReducer(state, { type: "uploaded", id: "x" })).toBe(state);
  });

  it("solo la que sube puede acabar bien, fallar o perderse", () => {
    const state = run([add(["a"])]);

    expect(queueReducer(state, { type: "uploaded", id: "a" })).toBe(state);
    expect(queueReducer(state, { type: "failed", id: "a", failure: FAILURE })).toBe(state);
    expect(queueReducer(state, { type: "lost", id: "a" })).toBe(state);
  });
});

describe("fallos", () => {
  it("el fallo de una guarda el motivo y no toca a las demás", () => {
    const state = run([
      add(["a", "b", "c"]),
      { type: "start", id: "a" },
      { type: "uploaded", id: "a" },
      { type: "start", id: "b" },
      { type: "failed", id: "b", failure: { code: "throttled", retryAfterSeconds: 10 } },
    ]);

    expect(statuses(state)).toEqual({ a: "uploaded", b: "failed", c: "queued" });
    expect(state.items[1]).toMatchObject({ failure: { code: "throttled", retryAfterSeconds: 10 } });
    expect(nextToUpload(state)).toBe("c");
  });

  it("una fallida se puede reintentar y vuelve a su sitio en el orden", () => {
    const state = run([
      add(["a", "b"]),
      { type: "start", id: "a" },
      { type: "failed", id: "a", failure: FAILURE },
      { type: "retry", id: "a" },
    ]);

    expect(statuses(state)).toEqual({ a: "queued", b: "queued" });
    expect(nextToUpload(state)).toBe("a");
  });

  it("solo se reintenta una fallida", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "a" }]);

    expect(queueReducer(state, { type: "retry", id: "a" })).toBe(state);
    expect(queueReducer(state, { type: "retry", id: "b" })).toBe(state);
  });
});

describe("respuesta perdida", () => {
  const lost = run([add(["a", "b"]), { type: "start", id: "a" }, { type: "lost", id: "a" }]);

  it("queda como desconocida y la cola sigue con las demás", () => {
    expect(statuses(lost)).toEqual({ a: "unknown", b: "queued" });
    expect(nextToUpload(lost)).toBe("b");
  });

  it("nunca se reintenta sola: ni la acción de reintentar la vuelve a poner en cola", () => {
    expect(queueReducer(lost, { type: "retry", id: "a" })).toBe(lost);
    expect(nextToUpload(run([{ type: "remove", id: "b" }], lost))).toBeNull();
  });

  it("se puede quitar tras comprobar la lista", () => {
    expect(run([{ type: "remove", id: "a" }], lost).items.map((item) => item.id)).toEqual(["b"]);
  });
});

describe("quitar", () => {
  it("quita una en cola, una fallida y una subida", () => {
    const state = run([
      add(["a", "b", "c"]),
      { type: "start", id: "a" },
      { type: "uploaded", id: "a" },
      { type: "start", id: "b" },
      { type: "failed", id: "b", failure: FAILURE },
    ]);

    expect(run([{ type: "remove", id: "a" }, { type: "remove", id: "b" }, { type: "remove", id: "c" }], state).items).toEqual([]);
  });

  it("no quita la que se está subiendo", () => {
    const state = run([add(["a"]), { type: "start", id: "a" }]);

    expect(queueReducer(state, { type: "remove", id: "a" })).toBe(state);
  });

  it("quitar una subida libera su id para volver a elegirla", () => {
    const state = run([add(["a"]), { type: "start", id: "a" }, { type: "uploaded", id: "a" }, { type: "remove", id: "a" }, add(["a"], 1)]);

    expect(statuses(state)).toEqual({ a: "queued" });
  });
});

describe("portada", () => {
  const upload = (id: string): QueueAction[] => [
    { type: "start", id },
    { type: "uploaded", id },
  ];
  const fail = (id: string): QueueAction[] => [
    { type: "start", id },
    { type: "failed", id, failure: FAILURE },
  ];

  it("es la primera de la selección que llega a subirse", () => {
    const state = run([add(["a", "b", "c"]), ...upload("a"), ...upload("b")]);

    expect(coverId(state, 0)).toBe("a");
  });

  it("si la primera falla, es la siguiente que se sube", () => {
    const state = run([add(["a", "b", "c"]), ...fail("a"), ...upload("b"), ...upload("c")]);

    expect(coverId(state, 0)).toBe("b");
  });

  it("una primera que se reintenta después no le quita la portada a la que ya se subió", () => {
    const state = run([add(["a", "b"]), ...fail("a"), ...upload("b"), { type: "retry", id: "a" }, ...upload("a")]);

    expect(coverId(state, 0)).toBe("b");
  });

  it("si el bien ya tiene fotos, la portada es la del servidor y no hay ninguna en la cola", () => {
    const state = run([add(["a"], 2), ...upload("a")]);

    expect(coverId(state, 2)).toBeNull();
  });

  it("sin ninguna subida no hay portada", () => {
    expect(coverId(run([add(["a"])]), 0)).toBeNull();
  });

  it("una de respuesta perdida no cuenta como subida", () => {
    const state = run([add(["a", "b"]), { type: "start", id: "a" }, { type: "lost", id: "a" }, ...upload("b")]);

    expect(coverId(state, 0)).toBe("b");
  });
});
