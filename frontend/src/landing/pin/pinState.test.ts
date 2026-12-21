import { describe, expect, it } from "vitest";

import {
  INITIAL_PIN_STATE,
  isMoving,
  pinOnScreen,
  pinReducer,
  showsToggle,
  type PinEvent,
  type PinState,
} from "./pinState";

const run = (events: PinEvent[], from: PinState = INITIAL_PIN_STATE) => events.reduce(pinReducer, from);
const running = run([{ type: "start" }, { type: "seen", onScreen: true }]);

describe("pinReducer", () => {
  it("empieza con el movimiento acotado, sin botón y sin nada en marcha", () => {
    expect(INITIAL_PIN_STATE.endless).toBe(false);
    expect(isMoving(INITIAL_PIN_STATE)).toBe(false);
    expect(showsToggle(INITIAL_PIN_STATE)).toBe(false);
  });

  it("al empezar el movimiento sin fin enseña el botón, pero no corre hasta medir que se ve", () => {
    const started = run([{ type: "start" }]);
    expect(showsToggle(started)).toBe(true);
    expect(isMoving(started)).toBe(false);
  });

  it("corre y enseña el botón sin fin, en pantalla y con la página visible", () => {
    expect(isMoving(running)).toBe(true);
    expect(showsToggle(running)).toBe(true);
  });

  it("pausa y reanuda", () => {
    const paused = pinReducer(running, { type: "toggle" });
    expect(paused.paused).toBe(true);
    expect(isMoving(paused)).toBe(false);
    expect(showsToggle(paused)).toBe(true);
    const resumed = pinReducer(paused, { type: "toggle" });
    expect(resumed.paused).toBe(false);
    expect(isMoving(resumed)).toBe(true);
  });

  it("no pausa nada mientras el movimiento no es sin fin", () => {
    expect(run([{ type: "toggle" }]).paused).toBe(false);
  });

  it("se detiene fuera de pantalla o bajo la hoja y vuelve al volver", () => {
    const hidden = pinReducer(running, { type: "seen", onScreen: false });
    expect(isMoving(hidden)).toBe(false);
    expect(showsToggle(hidden)).toBe(true);
    expect(isMoving(pinReducer(hidden, { type: "seen", onScreen: true }))).toBe(true);
  });

  it("se detiene con la página oculta y vuelve al mostrarse", () => {
    const hidden = pinReducer(running, { type: "pageVisibility", hidden: true });
    expect(isMoving(hidden)).toBe(false);
    expect(isMoving(pinReducer(hidden, { type: "pageVisibility", hidden: false }))).toBe(true);
  });

  it("una pausa se conserva aunque el pin salga y vuelva a verse", () => {
    const state = run(
      [{ type: "toggle" }, { type: "seen", onScreen: false }, { type: "seen", onScreen: true }],
      running,
    );
    expect(state.paused).toBe(true);
    expect(isMoving(state)).toBe(false);
  });

  it("un segundo start no cambia el estado", () => {
    expect(pinReducer(running, { type: "start" })).toBe(running);
  });

  it("no cambia de estado ante un evento que no cambia nada", () => {
    expect(pinReducer(running, { type: "seen", onScreen: true })).toBe(running);
    expect(pinReducer(running, { type: "pageVisibility", hidden: false })).toBe(running);
  });
});

describe("pinOnScreen", () => {
  const visible = { pinTop: 300, pinBottom: 600, viewTop: 56, viewBottom: 800, sheetTop: 700, faded: false };

  it("es verdadero con el pin dentro del contenedor y por encima de la hoja", () => {
    expect(pinOnScreen(visible)).toBe(true);
  });

  it("es verdadero con solo una franja del pin por encima de la hoja", () => {
    expect(pinOnScreen({ ...visible, sheetTop: 340 })).toBe(true);
  });

  it("es falso si la hoja ya tapa todo el pin", () => {
    expect(pinOnScreen({ ...visible, sheetTop: 300 })).toBe(false);
    expect(pinOnScreen({ ...visible, sheetTop: 120 })).toBe(false);
  });

  it("es verdadero con solo una franja del pin dentro del contenedor, por arriba y por abajo", () => {
    expect(pinOnScreen({ ...visible, pinTop: 10, pinBottom: 90 })).toBe(true);
    expect(pinOnScreen({ ...visible, pinTop: 760, pinBottom: 1000, sheetTop: 2000 })).toBe(true);
  });

  it("es falso con el pin entero por encima del contenedor", () => {
    expect(pinOnScreen({ ...visible, pinTop: -300, pinBottom: 56 })).toBe(false);
    expect(pinOnScreen({ ...visible, pinTop: -300, pinBottom: -10 })).toBe(false);
  });

  it("es falso con el pin entero por debajo del contenedor", () => {
    expect(pinOnScreen({ ...visible, pinTop: 800, pinBottom: 1000, sheetTop: 2000 })).toBe(false);
    expect(pinOnScreen({ ...visible, pinTop: 900, pinBottom: 1100, sheetTop: 2000 })).toBe(false);
  });

  it("es falso si el contenido está desvanecido aunque el pin esté a la vista", () => {
    expect(pinOnScreen({ ...visible, faded: true })).toBe(false);
  });
});
