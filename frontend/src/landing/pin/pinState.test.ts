import { describe, expect, it } from "vitest";

import {
  INITIAL_PIN_STATE,
  isDrawing,
  pinOnScreen,
  pinReducer,
  showsToggle,
  type PinEvent,
  type PinState,
} from "./pinState";

const run = (events: PinEvent[], from: PinState = INITIAL_PIN_STATE) => events.reduce(pinReducer, from);
const running = run([{ type: "start" }, { type: "firstFrame" }, { type: "seen", onScreen: true }]);

describe("pinReducer", () => {
  it("empieza en imagen, sin dibujar y sin botón", () => {
    expect(INITIAL_PIN_STATE.mode).toBe("image");
    expect(isDrawing(INITIAL_PIN_STATE)).toBe(false);
    expect(showsToggle(INITIAL_PIN_STATE)).toBe(false);
  });

  it("al empezar a descargar sigue con la imagen y sin botón", () => {
    const loading = run([{ type: "start" }]);
    expect(loading.mode).toBe("loading");
    expect(showsToggle(loading)).toBe(false);
    expect(isDrawing(run([{ type: "seen", onScreen: true }], loading))).toBe(false);
  });

  it("pasa a 3D solo después del primer fotograma de una descarga en curso", () => {
    expect(run([{ type: "firstFrame" }]).mode).toBe("image");
    expect(run([{ type: "start" }, { type: "firstFrame" }]).mode).toBe("3d");
  });

  it("dibuja y enseña el botón en 3D, en pantalla y con la página visible", () => {
    expect(isDrawing(running)).toBe(true);
    expect(showsToggle(running)).toBe(true);
  });

  it("pausa y reanuda", () => {
    const paused = pinReducer(running, { type: "toggle" });
    expect(paused.paused).toBe(true);
    expect(isDrawing(paused)).toBe(false);
    expect(showsToggle(paused)).toBe(true);
    const resumed = pinReducer(paused, { type: "toggle" });
    expect(resumed.paused).toBe(false);
    expect(isDrawing(resumed)).toBe(true);
  });

  it("no pausa nada mientras no hay 3D", () => {
    expect(run([{ type: "toggle" }]).paused).toBe(false);
    expect(run([{ type: "start" }, { type: "toggle" }]).paused).toBe(false);
  });

  it("deja de dibujar fuera de pantalla o bajo la hoja y vuelve al volver", () => {
    const hidden = pinReducer(running, { type: "seen", onScreen: false });
    expect(isDrawing(hidden)).toBe(false);
    expect(showsToggle(hidden)).toBe(true);
    expect(isDrawing(pinReducer(hidden, { type: "seen", onScreen: true }))).toBe(true);
  });

  it("deja de dibujar con la página oculta y vuelve al mostrarse", () => {
    const hidden = pinReducer(running, { type: "pageVisibility", hidden: true });
    expect(isDrawing(hidden)).toBe(false);
    expect(isDrawing(pinReducer(hidden, { type: "pageVisibility", hidden: false }))).toBe(true);
  });

  it("una pausa se conserva aunque el pin salga y vuelva a verse", () => {
    const state = run(
      [{ type: "toggle" }, { type: "seen", onScreen: false }, { type: "seen", onScreen: true }],
      running,
    );
    expect(state.paused).toBe(true);
    expect(isDrawing(state)).toBe(false);
  });

  it("vuelve a la imagen y quita el botón si falla la descarga", () => {
    const failed = run([{ type: "start" }, { type: "failed" }]);
    expect(failed.mode).toBe("image");
    expect(showsToggle(failed)).toBe(false);
    expect(isDrawing(failed)).toBe(false);
  });

  it("vuelve a la imagen y quita el botón si se pierde el contexto en 3D", () => {
    const lost = pinReducer(pinReducer(running, { type: "toggle" }), { type: "failed" });
    expect(lost.mode).toBe("image");
    expect(lost.paused).toBe(false);
    expect(showsToggle(lost)).toBe(false);
    expect(isDrawing(lost)).toBe(false);
  });

  it("un segundo start no saca al pin del 3D", () => {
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
