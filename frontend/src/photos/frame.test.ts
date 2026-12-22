import { describe, expect, it } from "vitest";

import {
  canEdit,
  canRotate,
  editorReducer,
  frameKeyAction,
  initialEditor,
  initialFrame,
  isValidFrame,
  moveFrame,
  outputSize,
  renderTransform,
  resizeFrame,
  rotatedSize,
  rotateQuarter,
  sourceRect,
  type Frame,
  type Size,
  type Turns,
} from "./frame";

const SIZES: Size[] = [
  { width: 400, height: 300 },
  { width: 401, height: 301 },
  { width: 1000, height: 1000 },
  { width: 1001, height: 3 * 1001 },
  { width: 4000, height: 3000 },
  { width: 4001, height: 2999 },
  { width: 800, height: 5000 },
  { width: 10000, height: 450 + 10 },
  { width: 5152, height: 7728 },
  { width: 7728, height: 5152 },
  { width: 12345, height: 6789 },
];

const TURNS: Turns[] = [0, 1, 2, 3];

// Generador determinista: los casos se repiten igual en cada pasada
function sequence(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state * 1_103_515_245 + 12_345) % 2_147_483_648;
    return state / 2_147_483_648;
  };
}

function expectValid(frame: Frame, shown: Size) {
  expect(isValidFrame(frame, shown)).toBe(true);
  expect(4 * frame.height).toBe(3 * frame.width);
  expect(frame.width).toBeGreaterThanOrEqual(400);
  expect(frame.height).toBeGreaterThanOrEqual(300);
  expect(frame.x).toBeGreaterThanOrEqual(0);
  expect(frame.y).toBeGreaterThanOrEqual(0);
  expect(frame.x + frame.width).toBeLessThanOrEqual(shown.width);
  expect(frame.y + frame.height).toBeLessThanOrEqual(shown.height);
  for (const value of Object.values(frame)) expect(Number.isInteger(value)).toBe(true);
}

describe("canEdit", () => {
  it.each([
    [{ width: 400, height: 300 }, true],
    [{ width: 5152, height: 7728 }, true],
    [{ width: 399, height: 300 }, false],
    [{ width: 400, height: 299 }, false],
    [{ width: 300, height: 400 }, false],
    [{ width: 1, height: 1 }, false],
  ])("%j admite 400 × 300: %s", (size, expected) => {
    expect(canEdit(size)).toBe(expected);
  });
});

describe("initialFrame", () => {
  it.each(SIZES)("es el mayor 4:3 de %j, válido y centrado", (size) => {
    const frame = initialFrame(size);

    expectValid(frame, size);
    expect(Math.abs(frame.x - (size.width - frame.width - frame.x))).toBeLessThanOrEqual(1);
    expect(Math.abs(frame.y - (size.height - frame.height - frame.y))).toBeLessThanOrEqual(1);
    // No cabe uno mayor: cuatro píxeles más de ancho se salen de la imagen
    const wider = frame.width + 4;
    expect(wider > size.width || (wider * 3) / 4 > size.height).toBe(true);
  });

  it("en una imagen horizontal 4:3 es la imagen entera", () => {
    expect(initialFrame({ width: 4000, height: 3000 })).toEqual({ x: 0, y: 0, width: 4000, height: 3000 });
  });

  it("en una vertical es una franja horizontal del ancho de la imagen", () => {
    expect(initialFrame({ width: 5152, height: 7728 })).toEqual({ x: 0, y: 1932, width: 5152, height: 3864 });
  });
});

describe("moveFrame", () => {
  const shown = { width: 2000, height: 1500 };
  const start: Frame = { x: 400, y: 300, width: 800, height: 600 };

  it("mueve el marco los píxeles pedidos", () => {
    expect(moveFrame(start, 50, -20, shown)).toEqual({ x: 450, y: 280, width: 800, height: 600 });
  });

  it("no lo saca de la imagen por ningún lado", () => {
    expect(moveFrame(start, -9999, -9999, shown)).toMatchObject({ x: 0, y: 0 });
    expect(moveFrame(start, 9999, 9999, shown)).toMatchObject({ x: 1200, y: 900 });
  });

  it("nunca cambia el tamaño y siempre es válido", () => {
    const next = sequence(1);
    for (let i = 0; i < 200; i += 1) {
      const moved = moveFrame(start, (next() - 0.5) * 6000, (next() - 0.5) * 6000, shown);
      expectValid(moved, shown);
      expect(moved).toMatchObject({ width: 800, height: 600 });
    }
  });

  it("redondea el desplazamiento a un píxel entero", () => {
    expect(moveFrame(start, 10.6, 0.4, shown)).toMatchObject({ x: 411, y: 300 });
  });
});

describe("resizeFrame", () => {
  const shown = { width: 3000, height: 2000 };
  const start: Frame = { x: 1000, y: 500, width: 800, height: 600 };

  it("mantiene el centro y la proporción", () => {
    expect(resizeFrame(start, 1200, shown)).toEqual({ x: 800, y: 350, width: 1200, height: 900 });
  });

  it("no baja de 400 × 300", () => {
    const smallest = resizeFrame(start, 100, shown);
    expect(smallest).toMatchObject({ width: 400, height: 300 });
    expectValid(smallest, shown);
    expect(resizeFrame(start, -50, shown)).toMatchObject({ width: 400, height: 300 });
  });

  it("no pasa del mayor 4:3 que cabe en la imagen", () => {
    const largest = resizeFrame(start, 99_999, shown);
    expect(largest).toEqual({ x: 68, y: 0, width: 2664, height: 1998 });
  });

  it("al crecer junto a un borde se desplaza para seguir dentro", () => {
    const corner: Frame = { x: 2200, y: 1400, width: 800, height: 600 };
    const grown = resizeFrame(corner, 1600, shown);
    expectValid(grown, shown);
    expect(grown).toMatchObject({ width: 1600, height: 1200, x: 1400, y: 800 });
  });

  it("redondea el ancho a un múltiplo de 4 para que el alto sea entero", () => {
    expect(resizeFrame(start, 1001, shown)).toMatchObject({ width: 1000, height: 750 });
    expect(resizeFrame(start, 1003.9, shown)).toMatchObject({ width: 1000, height: 750 });
  });

  it("cualquier ancho pedido da un marco válido en cualquier imagen", () => {
    const next = sequence(7);
    for (const size of SIZES) {
      const base = initialFrame(size);
      for (let i = 0; i < 60; i += 1) {
        const requested = (next() - 0.2) * 1.5 * size.width;
        expectValid(resizeFrame(base, requested, size), size);
      }
    }
  });
});

describe("isValidFrame", () => {
  const shown = { width: 2000, height: 1500 };
  const valid: Frame = { x: 10, y: 20, width: 800, height: 600 };

  it("acepta un marco 4:3 dentro de la imagen", () => {
    expect(isValidFrame(valid, shown)).toBe(true);
  });

  it.each([
    ["que no es 4:3", { ...valid, height: 601 }],
    ["más pequeño de 400 × 300", { x: 0, y: 0, width: 396, height: 297 }],
    ["con ancho 399", { x: 0, y: 0, width: 399, height: 300 }],
    ["que se sale por la derecha", { ...valid, x: 1300 }],
    ["que se sale por abajo", { ...valid, y: 1000 }],
    ["con una esquina negativa", { ...valid, x: -1 }],
    ["con coordenadas no enteras", { ...valid, x: 0.5 }],
    ["con un valor no finito", { ...valid, width: Number.POSITIVE_INFINITY }],
    ["con un valor no numérico", { ...valid, y: Number.NaN }],
  ])("rechaza un marco %s", (_name, frame) => {
    expect(isValidFrame(frame, shown)).toBe(false);
  });
});

describe("rotatedSize", () => {
  it("intercambia ancho y alto con un número impar de cuartos de vuelta", () => {
    const size = { width: 300, height: 200 };
    expect(rotatedSize(size, 0)).toEqual(size);
    expect(rotatedSize(size, 1)).toEqual({ width: 200, height: 300 });
    expect(rotatedSize(size, 2)).toEqual(size);
    expect(rotatedSize(size, 3)).toEqual({ width: 200, height: 300 });
  });
});

describe("rotateQuarter", () => {
  it("avanza un cuarto de vuelta y da la vuelta completa a las cuatro", () => {
    const size = { width: 4000, height: 3000 };
    let turns: Turns = 0;
    const seen: Turns[] = [];
    for (let i = 0; i < 4; i += 1) {
      turns = rotateQuarter(turns, size).turns;
      seen.push(turns);
    }
    expect(seen).toEqual([1, 2, 3, 0]);
  });

  it("reinicia el marco como el mayor 4:3 de la imagen girada", () => {
    const size = { width: 4000, height: 3000 };

    const once = rotateQuarter(0, size);

    expect(once.frame).toEqual(initialFrame({ width: 3000, height: 4000 }));
    expectValid(once.frame, rotatedSize(size, once.turns));
  });

  it.each(SIZES)("deja un marco válido en las cuatro orientaciones de %j", (size) => {
    let turns: Turns = 0;
    for (let i = 0; i < 4; i += 1) {
      const next = rotateQuarter(turns, size);
      turns = next.turns;
      const shown = rotatedSize(size, turns);
      if (canEdit(shown)) expectValid(next.frame, shown);
    }
  });
});

// Rotación a derechas de una rejilla de identificadores: el oráculo independiente de sourceRect
function rotateGrid(grid: number[][], quarterTurns: number): number[][] {
  let current = grid;
  for (let turn = 0; turn < quarterTurns; turn += 1) {
    const rows = current.length;
    const columns = current[0]!.length;
    current = Array.from({ length: columns }, (_row, y) =>
      Array.from({ length: rows }, (_cell, x) => current[rows - 1 - x]![y]!),
    );
  }
  return current;
}

describe("sourceRect", () => {
  const bitmap = { width: 7, height: 5 };
  const grid = Array.from({ length: bitmap.height }, (_row, v) =>
    Array.from({ length: bitmap.width }, (_cell, u) => v * 100 + u),
  );

  it.each(TURNS)("con %i cuartos de vuelta devuelve los píxeles del original que hay bajo el marco", (turns) => {
    const shown = rotatedSize(bitmap, turns);
    const rotated = rotateGrid(grid, turns);
    expect(rotated).toHaveLength(shown.height);
    expect(rotated[0]).toHaveLength(shown.width);

    for (const frame of [
      { x: 0, y: 0, width: 4, height: 3 },
      { x: 1, y: 1, width: 3, height: 2 },
      { x: 2, y: 0, width: 2, height: 4 },
      { x: 0, y: 0, width: shown.width, height: shown.height },
    ]) {
      if (frame.x + frame.width > shown.width || frame.y + frame.height > shown.height) continue;
      const ids: number[] = [];
      for (let y = frame.y; y < frame.y + frame.height; y += 1) {
        for (let x = frame.x; x < frame.x + frame.width; x += 1) ids.push(rotated[y]![x]!);
      }
      const columns = ids.map((id) => id % 100);
      const rows = ids.map((id) => Math.floor(id / 100));
      const expected = {
        x: Math.min(...columns),
        y: Math.min(...rows),
        width: Math.max(...columns) - Math.min(...columns) + 1,
        height: Math.max(...rows) - Math.min(...rows) + 1,
      };

      expect(sourceRect(frame, turns, bitmap)).toEqual(expected);
    }
  });

  it("sin giro es el propio marco", () => {
    const frame = { x: 10, y: 20, width: 800, height: 600 };
    expect(sourceRect(frame, 0, { width: 2000, height: 1500 })).toEqual(frame);
  });

  it.each(SIZES)("el recorte de un marco válido de %j queda dentro del original en las cuatro orientaciones", (size) => {
    for (const turns of TURNS) {
      const shown = rotatedSize(size, turns);
      if (!canEdit(shown)) continue;
      const frame = initialFrame(shown);
      const source = sourceRect(frame, turns, size);
      expect(source.x).toBeGreaterThanOrEqual(0);
      expect(source.y).toBeGreaterThanOrEqual(0);
      expect(source.x + source.width).toBeLessThanOrEqual(size.width);
      expect(source.y + source.height).toBeLessThanOrEqual(size.height);
      expect(source.width * source.height).toBe(frame.width * frame.height);
    }
  });
});

describe("renderTransform", () => {
  function apply(matrix: readonly number[], u: number, v: number): [number, number] {
    const [a, b, c, d, e, f] = matrix as [number, number, number, number, number, number];
    return [a * u + c * v + e, b * u + d * v + f];
  }

  it.each(TURNS)("con %i cuartos de vuelta lleva el recorte entero al lienzo de salida", (turns) => {
    const bitmap = { width: 5152, height: 7728 };
    const shown = rotatedSize(bitmap, turns);
    const frame = initialFrame(shown);
    const output = outputSize(frame);
    const matrix = renderTransform(frame, turns, bitmap, output.width);
    const source = sourceRect(frame, turns, bitmap);

    const corners = [
      apply(matrix, source.x, source.y),
      apply(matrix, source.x + source.width, source.y),
      apply(matrix, source.x, source.y + source.height),
      apply(matrix, source.x + source.width, source.y + source.height),
    ];
    const xs = corners.map(([x]) => x);
    const ys = corners.map(([, y]) => y);

    expect(Math.min(...xs)).toBeCloseTo(0, 6);
    expect(Math.min(...ys)).toBeCloseTo(0, 6);
    expect(Math.max(...xs)).toBeCloseTo(output.width, 6);
    expect(Math.max(...ys)).toBeCloseTo(output.height, 6);
  });

  it("gira a derechas: la esquina superior izquierda del original acaba arriba a la derecha", () => {
    const bitmap = { width: 4000, height: 3000 };
    const frame = initialFrame(rotatedSize(bitmap, 1));
    const output = outputSize(frame);
    const matrix = renderTransform(frame, 1, bitmap, output.width);

    const [x, y] = apply(matrix, 0, 0);

    expect(x).toBeGreaterThan(output.width - 1);
    expect(y).toBeLessThan(1);
  });
});

describe("outputSize", () => {
  it("es el propio marco cuando cabe en 1600 × 1200", () => {
    expect(outputSize({ x: 0, y: 0, width: 800, height: 600 })).toEqual({ width: 800, height: 600 });
  });

  it.each([[4000], [5152], [10_000], [1604]])("un marco de %i de ancho sale como mucho a 1600 × 1200", (width) => {
    const output = outputSize({ x: 0, y: 0, width, height: (width * 3) / 4 });
    expect(output.width).toBeLessThanOrEqual(1600);
    expect(output.height).toBeLessThanOrEqual(1200);
  });

  it("siempre es 4:3 exacto, con ancho múltiplo de 4, y cumple la tolerancia del servidor", () => {
    for (let width = 400; width <= 6000; width += 4) {
      const output = outputSize({ x: 0, y: 0, width, height: (width * 3) / 4 });
      expect(output.width % 4).toBe(0);
      expect(4 * output.height).toBe(3 * output.width);
      expect(Math.abs(3 * output.width - 4 * output.height)).toBeLessThanOrEqual(3);
      expect(output.width).toBeGreaterThanOrEqual(400);
      expect(output.height).toBeGreaterThanOrEqual(300);
    }
  });

  it("redondea hacia abajo un ancho que no es múltiplo de 4", () => {
    expect(outputSize({ x: 0, y: 0, width: 1003, height: 752 })).toEqual({ width: 1000, height: 750 });
  });
});

describe("el estado del editor", () => {
  const size = { width: 4000, height: 3000 };

  it("empieza sin girar y con el marco más grande", () => {
    expect(initialEditor(size)).toEqual({ size, turns: 0, frame: initialFrame(size) });
  });

  it("mover y cambiar de tamaño dejan un marco válido en la imagen girada", () => {
    let state = editorReducer(initialEditor(size), { type: "rotate" });
    state = editorReducer(state, { type: "resize", width: 1200 });
    state = editorReducer(state, { type: "move", dx: 99_999, dy: -99_999 });

    expect(state.turns).toBe(1);
    expectValid(state.frame, rotatedSize(size, state.turns));
    expect(state.frame).toEqual({ x: 3000 - 1200, y: 0, width: 1200, height: 900 });
  });

  it("no gira si en la imagen girada no cabe el marco mínimo", () => {
    const state = initialEditor({ width: 400, height: 300 });

    expect(canRotate(state)).toBe(false);
    expect(editorReducer(state, { type: "rotate" })).toBe(state);
    expect(canRotate(initialEditor(size))).toBe(true);
  });

  it("las flechas mueven, con Mayús diez veces más", () => {
    const state = initialEditor(size);

    expect(frameKeyAction("ArrowLeft", false, state)).toEqual({ type: "move", dx: -40, dy: 0 });
    expect(frameKeyAction("ArrowRight", false, state)).toEqual({ type: "move", dx: 40, dy: 0 });
    expect(frameKeyAction("ArrowUp", false, state)).toEqual({ type: "move", dx: 0, dy: -40 });
    expect(frameKeyAction("ArrowDown", true, state)).toEqual({ type: "move", dx: 0, dy: 400 });
  });

  it("+ y − cambian el tamaño y otras teclas no hacen nada", () => {
    const state = editorReducer(initialEditor(size), { type: "resize", width: 2000 });

    expect(frameKeyAction("+", false, state)).toEqual({ type: "resize", width: 2200 });
    expect(frameKeyAction("-", false, state)).toEqual({ type: "resize", width: 1800 });
    expect(frameKeyAction("Tab", false, state)).toBeNull();
    expect(frameKeyAction("Escape", false, state)).toBeNull();
  });

  it("el paso de tamaño nunca se pierde al redondear", () => {
    const state = editorReducer(initialEditor({ width: 440, height: 330 }), { type: "resize", width: 400 });
    const action = frameKeyAction("+", false, state);

    expect(action).not.toBeNull();
    expect(editorReducer(state, action!).frame.width).toBeGreaterThan(400);
  });
});
