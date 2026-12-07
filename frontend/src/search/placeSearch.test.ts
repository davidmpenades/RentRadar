import { describe, expect, it } from "vitest";

import {
  INITIAL_PLACE_STATE,
  placeQuery,
  placeStatus,
  placeTransition,
  stripInvisible,
  type PlaceSearchEvent,
  type PlaceSearchState,
  type PlaceSuggestion,
} from "./placeSearch";

const suggestion = (name: string, province = "Valencia"): PlaceSuggestion => ({
  ine_code: "46250",
  name,
  province,
  latitude: 39.47,
  longitude: -0.37,
  area_hectares: 13465,
});

const THREE = [suggestion("València"), suggestion("Valencia de Alcántara", "Cáceres"), suggestion("Valencia de Don Juan", "León")];
const ATTRIBUTION = "Obra derivada de NGMEP CC-BY 4.0 ign.es";

// Aplica los eventos en orden y devuelve el último estado y los efectos de la última transición
function run(events: PlaceSearchEvent[], from: PlaceSearchState = INITIAL_PLACE_STATE) {
  let state = from;
  let effects: ReturnType<typeof placeTransition>["effects"] = [];
  for (const event of events) {
    ({ state, effects } = placeTransition(state, event));
  }
  return { state, effects };
}

const edited = (raw: string): PlaceSearchEvent => ({ type: "edited", raw });
const responded = (query: string, results = THREE, mapReady = true): PlaceSearchEvent => ({
  type: "responded",
  query,
  results,
  attribution: ATTRIBUTION,
  mapReady,
});

// Estado con la lista abierta y tres resultados para «val»
const withResults = () => run([edited("val"), responded("val")]).state;

const char = (codePoint: number) => String.fromCodePoint(codePoint);

describe("stripInvisible", () => {
  it.each([
    { category: "Cc", codePoint: 0x07 },
    { category: "Cc (tabulador)", codePoint: 0x09 },
    { category: "Cf (espacio de ancho cero)", codePoint: 0x200b },
    { category: "Cf (inversión de sentido)", codePoint: 0x202e },
    { category: "Zl", codePoint: 0x2028 },
    { category: "Zp", codePoint: 0x2029 },
    { category: "Co", codePoint: 0xe000 },
    { category: "Cs (sustituto suelto)", codePoint: 0xd800 },
  ])("quita un carácter de la categoría $category", ({ codePoint }) => {
    expect(stripInvisible(`va${char(codePoint)}lencia`)).toBe("valencia");
  });

  it("quita varios a la vez, también al principio y al final", () => {
    expect(stripInvisible(`${char(0x200b)}va${char(0x202e)}${char(0x07)}${char(0x2028)}`)).toBe("va");
  });

  it.each(["València", "A Coruña", "Ayala/Aiara", "Castell d'Aro, Platja d'Aro i s'Agaró", "La  Zarza", "😀"])(
    "deja el texto legítimo «%s» como está",
    (text) => {
      expect(stripInvisible(text)).toBe(text);
    },
  );
});

describe("placeQuery", () => {
  it("recorta los extremos", () => {
    expect(placeQuery("  va  ")).toBe("va");
  });

  it.each(["", "   ", "a", " a "])("devuelve null con «%s» (menos de 2 caracteres)", (text) => {
    expect(placeQuery(text)).toBeNull();
  });

  it("acepta 2 caracteres, y 64 también con espacios alrededor", () => {
    expect(placeQuery("Ea")).toBe("Ea");
    const sixtyFour = "a".repeat(64);
    expect(placeQuery(`  ${sixtyFour}  `)).toBe(sixtyFour);
  });

  it("rechaza 65 caracteres", () => {
    expect(placeQuery("a".repeat(65))).toBeNull();
  });

  it("cuenta puntos de código y no unidades UTF-16", () => {
    // Un carácter fuera del plano básico ocupa dos unidades pero es un solo carácter
    expect(placeQuery("😀")).toBeNull();
    expect(placeQuery("a😀")).toBe("a😀");
    expect(placeQuery("😀".repeat(64))).toBe("😀".repeat(64));
    expect(placeQuery("😀".repeat(65))).toBeNull();
  });
});

describe("placeTransition: escribir", () => {
  it("el estado inicial está en reposo, con la lista cerrada y sin texto", () => {
    expect(INITIAL_PLACE_STATE).toMatchObject({ text: "", query: null, phase: "idle", open: false, chosen: false });
  });

  it("con 1 carácter no hay búsqueda: reposo, lista cerrada y se cancela lo pendiente", () => {
    const { state, effects } = run([edited("v")]);
    expect(state).toMatchObject({ text: "v", query: null, phase: "idle", open: false });
    expect(effects).toEqual([{ type: "cancel" }]);
  });

  it("con 2 caracteres se programa la petición, se abre la lista y pasa a buscar", () => {
    const { state, effects } = run([edited("va")]);
    expect(state).toMatchObject({ text: "va", query: "va", phase: "pending", open: true });
    expect(effects).toEqual([{ type: "cancel" }, { type: "schedule" }]);
  });

  it("quita los caracteres invisibles del texto que llega, tecleado o pegado", () => {
    const { state } = run([edited(`va${char(0x200b)}l${char(0x07)}`)]);
    expect(state.text).toBe("val");
    expect(state.query).toBe("val");
  });

  it("el campo conserva los espacios de los extremos y la petición va recortada", () => {
    const { state } = run([edited(" La Z ")]);
    expect(state.text).toBe(" La Z ");
    expect(state.query).toBe("La Z");
  });

  it("solo espacios no buscan", () => {
    expect(run([edited("    ")]).state).toMatchObject({ query: null, phase: "idle", open: false });
  });

  it("borrar hasta quedar con 1 carácter cierra la lista y descarta los resultados", () => {
    const { state, effects } = run([edited("v")], withResults());
    expect(state).toMatchObject({ phase: "idle", open: false, results: [], activeIndex: null });
    expect(effects).toEqual([{ type: "cancel" }]);
  });

  it("al seguir escribiendo se conservan los resultados anteriores mientras se busca", () => {
    const { state } = run([edited("vale")], withResults());
    expect(state).toMatchObject({ phase: "pending", open: true, activeIndex: null });
    expect(state.results).toEqual(THREE);
  });

  it("editar reinicia la opción activa, la espera de Intro y el bloqueo de tras elegir", () => {
    const afterChoice = run([{ type: "choose", index: 0, mapReady: true }], withResults()).state;
    expect(afterChoice.chosen).toBe(true);
    const { state } = run([edited("València x")], afterChoice);
    expect(state).toMatchObject({ chosen: false, pickWhenReady: false, open: true, phase: "pending" });
  });
});

describe("placeTransition: respuestas", () => {
  it("una respuesta de la consulta actual con resultados abre la lista con la cita", () => {
    const { state, effects } = run([edited("val"), responded("val")]);
    expect(state).toMatchObject({ phase: "results", open: true, attribution: ATTRIBUTION, activeIndex: null });
    expect(state.results).toEqual(THREE);
    expect(effects).toEqual([]);
  });

  it("una respuesta sin resultados deja la lista abierta en «empty»", () => {
    const { state } = run([edited("zzz"), responded("zzz", [])]);
    expect(state).toMatchObject({ phase: "empty", open: true, results: [] });
  });

  it("una respuesta de otra consulta se descarta", () => {
    const before = run([edited("vale")]).state;
    const { state, effects } = run([responded("val")], before);
    expect(state).toBe(before);
    expect(effects).toEqual([]);
  });

  it("una respuesta que llega después de elegir, de cerrar o de borrar se descarta", () => {
    const pending = run([edited("val")]).state;
    for (const event of [
      { type: "close" },
      { type: "clear" },
      { type: "choose", index: 0, mapReady: true },
    ] as PlaceSearchEvent[]) {
      const withOptions = { ...pending, results: THREE };
      const afterEvent = run([event], withOptions).state;
      const late = run([responded("val")], afterEvent);
      expect(late.state).toBe(afterEvent);
    }
  });

  it("un fallo de la consulta actual pasa a error y vacía los resultados", () => {
    const { state } = run([edited("val"), { type: "failed", query: "val", failure: { kind: "failed" } }], withResults());
    expect(state).toMatchObject({ phase: "failed", open: true, results: [], retryAfterSeconds: null });
  });

  it("un límite superado guarda los segundos y no reintenta solo", () => {
    const { state, effects } = run([
      edited("val"),
      { type: "failed", query: "val", failure: { kind: "throttled", retryAfterSeconds: 7 } },
    ]);
    expect(state).toMatchObject({ phase: "throttled", open: true, retryAfterSeconds: 7 });
    expect(effects).toEqual([]);
  });

  it("un fallo de otra consulta se descarta", () => {
    const before = run([edited("vale")]).state;
    const { state } = run([{ type: "failed", query: "val", failure: { kind: "failed" } }], before);
    expect(state).toBe(before);
  });
});

describe("placeTransition: flechas", () => {
  const down: PlaceSearchEvent = { type: "arrowDown" };
  const up: PlaceSearchEvent = { type: "arrowUp" };

  it("abajo va de ninguna a la primera y se detiene en la última sin dar la vuelta", () => {
    const indexes = [down, down, down, down, down].map((_, count, all) => run(all.slice(0, count + 1), withResults()).state.activeIndex);
    expect(indexes).toEqual([0, 1, 2, 2, 2]);
  });

  it("arriba va de ninguna a la última y se detiene en la primera sin dar la vuelta", () => {
    const indexes = [up, up, up, up, up].map((_, count, all) => run(all.slice(0, count + 1), withResults()).state.activeIndex);
    expect(indexes).toEqual([2, 1, 0, 0, 0]);
  });

  it("no hacen nada con la lista cerrada, buscando, sin resultados o en error", () => {
    const closed = run([{ type: "close" }], withResults()).state;
    const searching = run([edited("vale")]).state;
    const empty = run([edited("zzz"), responded("zzz", [])]).state;
    const failed = run([edited("val"), { type: "failed", query: "val", failure: { kind: "failed" } }]).state;
    for (const before of [closed, searching, empty, failed]) {
      expect(run([down], before).state).toBe(before);
      expect(run([up], before).state).toBe(before);
    }
  });

  it("siguen funcionando con el mapa sin cargar, que deja las opciones a la vista", () => {
    const unavailable = run([{ type: "choose", index: 1, mapReady: false }], withResults()).state;
    expect(run([down], unavailable).state.activeIndex).toBe(0);
  });
});

describe("placeTransition: Intro", () => {
  const enter = (mapReady = true): PlaceSearchEvent => ({ type: "enter", mapReady });

  it("con la lista cerrada no hace nada", () => {
    const closed = run([{ type: "close" }], withResults()).state;
    expect(run([enter()], closed).state).toBe(closed);
    expect(run([enter()]).state).toBe(INITIAL_PLACE_STATE);
  });

  it("con una opción activa elige esa", () => {
    const { state, effects } = run([{ type: "arrowDown" }, { type: "arrowDown" }, enter()], withResults());
    expect(state.text).toBe("Valencia de Alcántara");
    expect(effects).toContainEqual({ type: "center", suggestion: THREE[1] });
  });

  it("sin opción activa y con resultados elige la primera", () => {
    const { state, effects } = run([enter()], withResults());
    expect(state).toMatchObject({ text: "València", open: false, chosen: true });
    expect(effects).toEqual([{ type: "cancel" }, { type: "center", suggestion: THREE[0] }]);
  });

  it("con la petición pendiente espera: no elige y marca que elija al llegar", () => {
    const pending = run([edited("val")]).state;
    const { state, effects } = run([enter()], pending);
    expect(state).toMatchObject({ pickWhenReady: true, phase: "pending", text: "val" });
    expect(effects).toEqual([]);
  });

  it("al llegar la respuesta de un Intro en espera, elige la primera opción", () => {
    const { state, effects } = run([edited("val"), enter(), responded("val")]);
    expect(state).toMatchObject({ text: "València", open: false, chosen: true, pickWhenReady: false, phase: "idle" });
    expect(effects).toEqual([{ type: "cancel" }, { type: "center", suggestion: THREE[0] }]);
  });

  it("si se edita el texto antes de que llegue la respuesta, no elige", () => {
    const { state } = run([edited("val"), enter(), edited("vale"), responded("val")]);
    expect(state).toMatchObject({ pickWhenReady: false, phase: "pending", text: "vale" });
    expect(state.chosen).toBe(false);
  });

  it("si se borra el texto antes de que llegue la respuesta, no elige", () => {
    const { state } = run([edited("val"), enter(), { type: "clear" }, responded("val")]);
    expect(state).toMatchObject({ text: "", chosen: false, phase: "idle", open: false });
  });

  it("si la respuesta de un Intro en espera no trae resultados, queda en «empty» y no elige", () => {
    const { state, effects } = run([edited("zzz"), enter(), responded("zzz", [])]);
    expect(state).toMatchObject({ phase: "empty", pickWhenReady: false, chosen: false });
    expect(effects).toEqual([]);
  });

  it("si la respuesta de un Intro en espera llega con el mapa sin cargar, avisa y no mueve nada", () => {
    const { state, effects } = run([edited("val"), enter(), responded("val", THREE, false)]);
    expect(state).toMatchObject({ phase: "mapUnavailable", open: true, text: "val", pickWhenReady: false });
    expect(effects).toEqual([]);
  });

  it("si un fallo llega con un Intro en espera, no elige", () => {
    const { state } = run([edited("val"), enter(), { type: "failed", query: "val", failure: { kind: "failed" } }]);
    expect(state).toMatchObject({ phase: "failed", pickWhenReady: false, chosen: false });
  });
});

describe("placeTransition: elegir", () => {
  it("con el mapa cargado pone el nombre, cierra la lista, bloquea la reapertura y pide el centrado", () => {
    const { state, effects } = run([{ type: "choose", index: 1, mapReady: true }], withResults());
    expect(state).toMatchObject({
      text: "Valencia de Alcántara",
      open: false,
      phase: "idle",
      chosen: true,
      results: [],
      activeIndex: null,
    });
    expect(effects).toEqual([{ type: "cancel" }, { type: "center", suggestion: THREE[1] }]);
  });

  it("con el mapa sin cargar avisa, deja el texto y las opciones y no pide el centrado", () => {
    const { state, effects } = run([{ type: "choose", index: 1, mapReady: false }], withResults());
    expect(state).toMatchObject({ phase: "mapUnavailable", open: true, text: "val", chosen: false });
    expect(state.results).toEqual(THREE);
    expect(effects).toEqual([]);
  });

  it("cuando el mapa carga, la misma opción puede volver a elegirse", () => {
    const { state, effects } = run(
      [
        { type: "choose", index: 1, mapReady: false },
        { type: "choose", index: 1, mapReady: true },
      ],
      withResults(),
    );
    expect(state).toMatchObject({ text: "Valencia de Alcántara", chosen: true, open: false });
    expect(effects).toContainEqual({ type: "center", suggestion: THREE[1] });
  });

  it("un índice que no existe no hace nada", () => {
    const before = withResults();
    expect(run([{ type: "choose", index: 9, mapReady: true }], before).state).toBe(before);
    expect(run([{ type: "choose", index: -1, mapReady: true }], before).state).toBe(before);
  });

  it("tras elegir no se reabre la lista hasta que se edita el texto", () => {
    const chosen = run([{ type: "choose", index: 0, mapReady: true }], withResults()).state;
    // Ni una respuesta tardía ni las flechas ni Intro la reabren
    expect(run([responded("val")], chosen).state.open).toBe(false);
    expect(run([{ type: "arrowDown" }], chosen).state.open).toBe(false);
    expect(run([{ type: "enter", mapReady: true }], chosen).state.open).toBe(false);
    // Editar sí
    expect(run([edited("València s")], chosen).state.open).toBe(true);
  });
});

describe("placeTransition: cerrar, borrar y reintentar", () => {
  it("cerrar con la lista abierta la cierra, conserva el texto y no cancela si no había petición", () => {
    const { state, effects } = run([{ type: "close" }], withResults());
    expect(state).toMatchObject({ open: false, phase: "idle", text: "val", results: [], activeIndex: null });
    expect(effects).toEqual([]);
  });

  it("cerrar mientras se busca cancela la petición y la espera de Intro", () => {
    const { state, effects } = run([edited("val"), { type: "enter", mapReady: true }, { type: "close" }]);
    expect(state).toMatchObject({ open: false, phase: "idle", pickWhenReady: false, text: "val" });
    expect(effects).toEqual([{ type: "cancel" }]);
  });

  it("cerrar conserva el municipio elegido", () => {
    const chosen = run([{ type: "choose", index: 0, mapReady: true }], withResults()).state;
    expect(run([{ type: "close" }], chosen).state).toMatchObject({ chosen: true, text: "València" });
  });

  it("cerrar con todo cerrado no cambia nada", () => {
    expect(run([{ type: "close" }]).state).toBe(INITIAL_PLACE_STATE);
  });

  it("borrar vacía el campo, cierra la lista, desbloquea y cancela", () => {
    const chosen = run([{ type: "choose", index: 0, mapReady: true }], withResults()).state;
    const { state, effects } = run([{ type: "clear" }], chosen);
    expect(state).toMatchObject({ text: "", query: null, phase: "idle", open: false, chosen: false, results: [] });
    expect(effects).toEqual([{ type: "cancel" }]);
  });

  it("reintentar tras un error vuelve a pedir al momento", () => {
    const failed = run([edited("val"), { type: "failed", query: "val", failure: { kind: "failed" } }]).state;
    const { state, effects } = run([{ type: "retry" }], failed);
    expect(state).toMatchObject({ phase: "pending", open: true, query: "val" });
    expect(effects).toEqual([{ type: "runNow" }]);
  });

  it("reintentar no hace nada tras un límite superado ni en reposo", () => {
    const throttled = run([
      edited("val"),
      { type: "failed", query: "val", failure: { kind: "throttled", retryAfterSeconds: 3 } },
    ]).state;
    expect(run([{ type: "retry" }], throttled).state).toBe(throttled);
    expect(run([{ type: "retry" }]).state).toBe(INITIAL_PLACE_STATE);
  });
});

describe("placeStatus", () => {
  it("devuelve el estado de la búsqueda de cada fase", () => {
    expect(placeStatus(run([edited("val")]).state)).toEqual({ kind: "searching" });
    expect(placeStatus(withResults())).toEqual({ kind: "count", count: 3 });
    expect(placeStatus(run([edited("zzz"), responded("zzz", [])]).state)).toEqual({ kind: "empty" });
    expect(
      placeStatus(run([edited("val"), { type: "failed", query: "val", failure: { kind: "throttled", retryAfterSeconds: 7 } }]).state),
    ).toEqual({ kind: "throttled", seconds: 7 });
    expect(placeStatus(run([edited("val"), { type: "failed", query: "val", failure: { kind: "failed" } }]).state)).toEqual({
      kind: "failed",
    });
    expect(placeStatus(run([{ type: "choose", index: 0, mapReady: false }], withResults()).state)).toEqual({
      kind: "mapUnavailable",
    });
  });

  it("en reposo no hay estado", () => {
    expect(placeStatus(INITIAL_PLACE_STATE)).toBeNull();
    expect(placeStatus(run([edited("v")]).state)).toBeNull();
  });

  it("cuenta 1 y 8 resultados tal cual", () => {
    const one = run([edited("val"), responded("val", [suggestion("València")])]).state;
    expect(placeStatus(one)).toEqual({ kind: "count", count: 1 });
    const eight = run([edited("val"), responded("val", Array.from({ length: 8 }, (_, i) => suggestion(`Val ${i}`)))]).state;
    expect(placeStatus(eight)).toEqual({ kind: "count", count: 8 });
  });
});
