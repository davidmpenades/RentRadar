import { describe, expect, it } from "vitest";

import { es } from "../i18n/es";
import {
  displayNameReducer,
  displayNameStatusText,
  INITIAL_DISPLAY_NAME,
  isDisplayNameInvalid,
  isDisplayNameProblem,
  type DisplayNameEvent,
  type DisplayNameState,
} from "./displayNameState";

const run = (events: DisplayNameEvent[], from: DisplayNameState = INITIAL_DISPLAY_NAME) =>
  events.reduce(displayNameReducer, from);

const ready = (text = "Ana") => run([{ kind: "loaded", displayName: text }]);
const text = es.profile.displayName;

describe("displayNameReducer: la carga", () => {
  it("empieza cargando, sin campo editable", () => {
    expect(INITIAL_DISPLAY_NAME.load).toBe("loading");
    expect(displayNameReducer(INITIAL_DISPLAY_NAME, { kind: "edited", text: "x" })).toBe(INITIAL_DISPLAY_NAME);
    expect(displayNameReducer(INITIAL_DISPLAY_NAME, { kind: "saveStarted" })).toBe(INITIAL_DISPLAY_NAME);
  });

  it("cargado pone el valor del servidor en el campo", () => {
    expect(ready("Ana López")).toMatchObject({ load: "ready", text: "Ana López", phase: "idle" });
  });

  it("una carga fallida guarda el motivo y reintentar vuelve a cargar", () => {
    const failed = run([{ kind: "loadFailed", reason: "network" }]);

    expect(failed).toMatchObject({ load: "failed", loadFailure: "network" });
    expect(displayNameReducer(failed, { kind: "loadStarted" })).toEqual(INITIAL_DISPLAY_NAME);
  });
});

describe("displayNameReducer: escribir y guardar", () => {
  it("escribir cambia el texto y limpia el resultado anterior", () => {
    const rejected = run([{ kind: "edited", text: "a@b" }, { kind: "saveStarted" }, { kind: "rejected", code: "has_at_sign" }], ready());

    const next = displayNameReducer(rejected, { kind: "edited", text: "Ana" });

    expect(next).toMatchObject({ text: "Ana", phase: "idle", code: null });
  });

  it("mientras guarda, escribir o guardar de nuevo no cambia nada", () => {
    const saving = run([{ kind: "edited", text: "Eva" }, { kind: "saveStarted" }], ready());

    expect(displayNameReducer(saving, { kind: "edited", text: "Otra" })).toBe(saving);
    expect(displayNameReducer(saving, { kind: "saveStarted" })).toBe(saving);
  });

  it("guardado sustituye el texto por el valor del servidor, no por un recorte local", () => {
    const state = run(
      [{ kind: "edited", text: "  Ana   López " }, { kind: "saveStarted" }, { kind: "saved", displayName: "Ana López" }],
      ready(),
    );

    expect(state).toMatchObject({ text: "Ana López", phase: "saved" });
  });

  it("guardar vacío es quitar el alias", () => {
    const state = run([{ kind: "edited", text: "  " }, { kind: "saveStarted" }, { kind: "saved", displayName: "" }], ready());

    expect(state).toMatchObject({ text: "", phase: "removed" });
  });

  it.each([
    ["un rechazo", { kind: "rejected", code: "reserved" }, "rejected"],
    ["un límite de cambios", { kind: "throttled", retryAfterSeconds: 600 }, "throttled"],
    ["un fallo", { kind: "saveFailed", reason: "network" }, "failed"],
  ] satisfies [string, DisplayNameEvent, string][])("%s conserva lo escrito", (_name, event, phase) => {
    const state = run([{ kind: "edited", text: "Mi texto" }, { kind: "saveStarted" }, event], ready());

    expect(state).toMatchObject({ text: "Mi texto", phase });
  });

  it("un resultado nuevo borra los datos del anterior", () => {
    const state = run(
      [
        { kind: "saveStarted" },
        { kind: "throttled", retryAfterSeconds: 90 },
        { kind: "saveStarted" },
        { kind: "saveFailed", reason: "timeout" },
      ],
      ready(),
    );

    expect(state).toMatchObject({ phase: "failed", failure: "timeout", retryAfterSeconds: null, code: null });
  });
});

describe("displayNameStatusText", () => {
  it("cargando y carga fallida dicen su motivo", () => {
    expect(displayNameStatusText(INITIAL_DISPLAY_NAME)).toBe(text.loading);
    expect(displayNameStatusText(run([{ kind: "loadFailed", reason: "server" }]))).toBe(text.failures.server);
  });

  it("en reposo no dice nada", () => {
    expect(displayNameStatusText(ready())).toBe("");
  });

  it("guardando, guardado y quitado se anuncian con su texto", () => {
    expect(displayNameStatusText(run([{ kind: "saveStarted" }], ready()))).toBe(text.saving);
    expect(displayNameStatusText(run([{ kind: "saveStarted" }, { kind: "saved", displayName: "Ana" }], ready()))).toBe(text.saved);
    expect(displayNameStatusText(run([{ kind: "saveStarted" }, { kind: "saved", displayName: "" }], ready()))).toBe(text.removed);
  });

  it.each(Object.keys(text.rejections) as (keyof typeof text.rejections)[])("el rechazo %s tiene su texto", (code) => {
    expect(displayNameStatusText(run([{ kind: "rejected", code }], ready()))).toBe(text.rejections[code]);
  });

  it.each([
    [1, "1"],
    [60, "1"],
    [61, "2"],
    [1800, "30"],
  ])("un límite de %i s dice %s min", (seconds, minutes) => {
    const state = run([{ kind: "throttled", retryAfterSeconds: seconds }], ready());

    expect(displayNameStatusText(state)).toBe(text.throttled.replace("{minutes}", minutes));
  });

  it.each(["network", "timeout", "server", "invalid", "csrf", "request"] as const)("el fallo %s tiene su texto", (reason) => {
    expect(displayNameStatusText(run([{ kind: "saveFailed", reason }], ready()))).toBe(text.failures[reason]);
  });

  it("un 413 dice lo mismo que el límite de longitud", () => {
    expect(displayNameStatusText(run([{ kind: "saveFailed", reason: "tooLarge" }], ready()))).toBe(text.rejections.too_long);
  });
});

describe("marcas del campo", () => {
  it("solo un rechazo o un texto desmedido marcan el campo como inválido", () => {
    expect(isDisplayNameInvalid(run([{ kind: "rejected", code: "too_short" }], ready()))).toBe(true);
    expect(isDisplayNameInvalid(run([{ kind: "saveFailed", reason: "tooLarge" }], ready()))).toBe(true);
    expect(isDisplayNameInvalid(run([{ kind: "saveFailed", reason: "network" }], ready()))).toBe(false);
    expect(isDisplayNameInvalid(run([{ kind: "throttled", retryAfterSeconds: 60 }], ready()))).toBe(false);
    expect(isDisplayNameInvalid(ready())).toBe(false);
  });

  it("lo que sale mal se pinta como problema y lo demás no", () => {
    expect(isDisplayNameProblem(run([{ kind: "loadFailed", reason: "network" }]))).toBe(true);
    expect(isDisplayNameProblem(run([{ kind: "rejected", code: "reserved" }], ready()))).toBe(true);
    expect(isDisplayNameProblem(run([{ kind: "throttled", retryAfterSeconds: 60 }], ready()))).toBe(true);
    expect(isDisplayNameProblem(run([{ kind: "saveFailed", reason: "server" }], ready()))).toBe(true);
    expect(isDisplayNameProblem(run([{ kind: "saveStarted" }, { kind: "saved", displayName: "Ana" }], ready()))).toBe(false);
    expect(isDisplayNameProblem(INITIAL_DISPLAY_NAME)).toBe(false);
  });
});
