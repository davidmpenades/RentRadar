import { describe, expect, it, vi } from "vitest";

import {
  classifySuggestionFailure,
  createMunicipalitiesFetcher,
  suggestionListSchema,
  ThrottledError,
} from "./municipalities";
import { HttpStatusError, NetworkError, RequestTimeoutError, type FetchInit } from "./publicAssets";
import { InvalidResponseError } from "./validate";

const TIMEOUT_MS = 10_000;
const ATTRIBUTION = "Obra derivada de NGMEP CC-BY 4.0 ign.es";

const municipality = (overrides: Record<string, unknown> = {}) => ({
  ine_code: "46250",
  name: "València",
  province: "Valencia",
  latitude: 39.4697,
  longitude: -0.3774,
  area_hectares: 13465.1,
  ...overrides,
});

const validBody = (results: unknown[] = [municipality()]) => ({ results, attribution: ATTRIBUTION });

function jsonResponse(body: unknown, init: ResponseInit = {}): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
    ...init,
  });
}

type Fetch = (input: string, init: FetchInit) => Promise<Response>;

// Un temporizador a mano: el test decide cuándo vence
function manualTimer() {
  const callbacks = new Map<number, () => void>();
  let next = 1;
  return {
    setTimer: (callback: () => void) => {
      const handle = next++;
      callbacks.set(handle, callback);
      return handle;
    },
    clearTimer: (handle: number) => void callbacks.delete(handle),
    fire: () => [...callbacks.values()].forEach((callback) => callback()),
    get pending() {
      return callbacks.size;
    },
  };
}

function fetcherWith(fetch: Fetch, timer = manualTimer()) {
  return {
    timer,
    fetchSuggestions: createMunicipalitiesFetcher({
      fetch,
      setTimer: timer.setTimer,
      clearTimer: timer.clearTimer,
      timeoutMs: TIMEOUT_MS,
    }),
  };
}

const caught = async (promise: Promise<unknown>) => {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("la promesa no falló");
};

describe("petición de sugerencias", () => {
  it("pide a una dirección relativa, con el texto como único parámetro, sin credenciales ni cabeceras", async () => {
    const fetch = vi.fn<Fetch>(async () => jsonResponse(validBody()));
    const { fetchSuggestions } = fetcherWith(fetch);
    await fetchSuggestions("valencia", new AbortController().signal);
    expect(fetch).toHaveBeenCalledTimes(1);
    const [url, init] = fetch.mock.calls[0] ?? [];
    expect(url).toBe("/api/v1/public/municipalities/?q=valencia");
    expect(init?.credentials).toBe("omit");
    expect(Object.keys(init ?? {}).sort()).toEqual(["credentials", "signal"]);
  });

  it("codifica el texto: los separadores de la dirección no escapan del parámetro", async () => {
    const fetch = vi.fn<Fetch>(async () => jsonResponse(validBody()));
    const { fetchSuggestions } = fetcherWith(fetch);
    await fetchSuggestions("a&b=c d#e?f", new AbortController().signal);
    expect(fetch.mock.calls[0]?.[0]).toBe("/api/v1/public/municipalities/?q=a%26b%3Dc+d%23e%3Ff");
  });

  it("codifica las letras con tilde en UTF-8", async () => {
    const fetch = vi.fn<Fetch>(async () => jsonResponse(validBody()));
    const { fetchSuggestions } = fetcherWith(fetch);
    await fetchSuggestions("València", new AbortController().signal);
    expect(fetch.mock.calls[0]?.[0]).toBe("/api/v1/public/municipalities/?q=Val%C3%A8ncia");
  });

  it("devuelve la lista validada", async () => {
    const { fetchSuggestions } = fetcherWith(async () => jsonResponse(validBody([municipality(), municipality({ name: "Valencia de Alcántara" })])));
    const list = await fetchSuggestions("val", new AbortController().signal);
    expect(list.results.map((result) => result.name)).toEqual(["València", "Valencia de Alcántara"]);
    expect(list.attribution).toBe(ATTRIBUTION);
  });

  it("un 200 que no es JSON (el index.html de Vite) es una respuesta inválida", async () => {
    const { fetchSuggestions } = fetcherWith(async () => new Response("<html></html>", { status: 200, headers: { "Content-Type": "text/html" } }));
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
  });

  it("un 200 con un cuerpo que no es JSON es una respuesta inválida", async () => {
    const { fetchSuggestions } = fetcherWith(async () => new Response("{no", { status: 200, headers: { "Content-Type": "application/json" } }));
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
  });

  it("un 200 con la forma equivocada es una respuesta inválida", async () => {
    const { fetchSuggestions } = fetcherWith(async () => jsonResponse({ results: "no", attribution: ATTRIBUTION }));
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
  });

  it.each([400, 405, 500, 503, 404])("el estado %i es un error de estado y no se lee el cuerpo", async (status) => {
    const response = jsonResponse({ code: "invalid_fields", detail: "texto del servidor" }, { status });
    const json = vi.spyOn(response, "json");
    const text = vi.spyOn(response, "text");
    const { fetchSuggestions } = fetcherWith(async () => response);
    const error = await caught(fetchSuggestions("val", new AbortController().signal));
    expect(error).toBeInstanceOf(HttpStatusError);
    expect((error as HttpStatusError).status).toBe(status);
    expect(json).not.toHaveBeenCalled();
    expect(text).not.toHaveBeenCalled();
    expect((error as Error).message).not.toContain("texto del servidor");
  });

  it("sin red es un error de red", async () => {
    const { fetchSuggestions } = fetcherWith(async () => {
      throw new TypeError("Failed to fetch");
    });
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(NetworkError);
  });

  it("un error que no es de red se propaga tal cual", async () => {
    const { fetchSuggestions } = fetcherWith(async () => {
      throw new RangeError("fallo del código");
    });
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(RangeError);
  });
});

describe("límite superado (429)", () => {
  const throttled = (body: unknown, contentType = "application/json") =>
    new Response(typeof body === "string" ? body : JSON.stringify(body), { status: 429, headers: { "Content-Type": contentType } });

  it("con retry_after válido lanza ThrottledError con los segundos", async () => {
    const { fetchSuggestions } = fetcherWith(async () => throttled({ code: "throttled", retry_after: 7 }));
    const error = await caught(fetchSuggestions("val", new AbortController().signal));
    expect(error).toBeInstanceOf(ThrottledError);
    expect((error as ThrottledError).retryAfterSeconds).toBe(7);
  });

  it("acepta los params del formato único de errores", async () => {
    const { fetchSuggestions } = fetcherWith(async () => throttled({ code: "throttled", params: { scope: "x" }, retry_after: 30 }));
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(ThrottledError);
  });

  it.each([
    { what: "retry_after 0", body: { code: "throttled", retry_after: 0 } },
    { what: "retry_after decimal", body: { code: "throttled", retry_after: 1.5 } },
    { what: "retry_after negativo", body: { code: "throttled", retry_after: -3 } },
    { what: "retry_after en texto", body: { code: "throttled", retry_after: "7" } },
    { what: "retry_after por encima de un día", body: { code: "throttled", retry_after: 86_401 } },
    { what: "sin retry_after", body: { code: "throttled" } },
    { what: "una clave de más", body: { code: "throttled", retry_after: 7, extra: true } },
    { what: "un cuerpo que no es un objeto", body: [] },
  ])("con $what es una respuesta inválida", async ({ body }) => {
    const { fetchSuggestions } = fetcherWith(async () => throttled(body));
    expect(await caught(fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
  });

  it("sin JSON o con un JSON roto es una respuesta inválida", async () => {
    const html = fetcherWith(async () => throttled("<html></html>", "text/html"));
    expect(await caught(html.fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
    const broken = fetcherWith(async () => throttled("{no"));
    expect(await caught(broken.fetchSuggestions("val", new AbortController().signal))).toBeInstanceOf(InvalidResponseError);
  });
});

describe("tiempo máximo y aborto", () => {
  // Un fetch que no responde nunca, pero que respeta la señal como el real
  const hanging: Fetch = (_input, init) =>
    new Promise((_resolve, reject) => {
      init.signal.addEventListener("abort", () => reject(new DOMException("abortado", "AbortError")));
    });

  it("si la API no responde, vence el tiempo máximo y es un RequestTimeoutError", async () => {
    const { fetchSuggestions, timer } = fetcherWith(hanging);
    const result = caught(fetchSuggestions("val", new AbortController().signal));
    expect(timer.pending).toBe(1);
    timer.fire();
    expect(await result).toBeInstanceOf(RequestTimeoutError);
  });

  it("el temporizador se limpia al terminar", async () => {
    const { fetchSuggestions, timer } = fetcherWith(async () => jsonResponse(validBody()));
    await fetchSuggestions("val", new AbortController().signal);
    expect(timer.pending).toBe(0);
  });

  it("si quien pide aborta, sale un AbortError y no un error de tiempo", async () => {
    const controller = new AbortController();
    const { fetchSuggestions } = fetcherWith(hanging);
    const result = caught(fetchSuggestions("val", controller.signal));
    controller.abort();
    const error = await result;
    expect((error as Error).name).toBe("AbortError");
    expect(error).not.toBeInstanceOf(RequestTimeoutError);
  });

  it("con la señal ya abortada no llega a pedir", async () => {
    const fetch = vi.fn<Fetch>(async () => jsonResponse(validBody()));
    const { fetchSuggestions } = fetcherWith(fetch);
    const controller = new AbortController();
    controller.abort();
    await caught(fetchSuggestions("val", controller.signal));
    expect(fetch).not.toHaveBeenCalled();
  });
});

describe("suggestionListSchema", () => {
  const accepts = (body: unknown) => suggestionListSchema.safeParse(body).success;

  it("acepta una respuesta válida, con 0 y con 8 resultados", () => {
    expect(accepts(validBody())).toBe(true);
    expect(accepts(validBody([]))).toBe(true);
    expect(accepts(validBody(Array.from({ length: 8 }, () => municipality())))).toBe(true);
  });

  it("rechaza 9 resultados", () => {
    expect(accepts(validBody(Array.from({ length: 9 }, () => municipality())))).toBe(false);
  });

  it("rechaza una clave de más o de menos en la raíz", () => {
    expect(accepts({ ...validBody(), total: 1 })).toBe(false);
    expect(accepts({ results: [] })).toBe(false);
    expect(accepts({ attribution: ATTRIBUTION })).toBe(false);
  });

  it("rechaza una cita vacía o que no es texto, y unos resultados que no son una lista", () => {
    expect(accepts({ results: [], attribution: "" })).toBe(false);
    expect(accepts({ results: [], attribution: 3 })).toBe(false);
    expect(accepts({ results: {}, attribution: ATTRIBUTION })).toBe(false);
    expect(accepts(null)).toBe(false);
  });

  it("rechaza una clave de más en un resultado (por ejemplo, la población)", () => {
    expect(accepts(validBody([municipality({ population: 800000 })]))).toBe(false);
  });

  it.each(["ine_code", "name", "province", "latitude", "longitude", "area_hectares"])(
    "rechaza un resultado sin %s",
    (field) => {
      const without = Object.fromEntries(Object.entries(municipality()).filter(([key]) => key !== field));
      expect(accepts(validBody([without]))).toBe(false);
    },
  );

  it.each([
    { field: "ine_code", value: 46250 },
    { field: "name", value: null },
    { field: "province", value: ["Valencia"] },
    { field: "latitude", value: "39.4" },
    { field: "longitude", value: null },
    { field: "area_hectares", value: "13465" },
    { field: "name", value: "" },
    { field: "ine_code", value: "" },
    { field: "province", value: "" },
  ])("rechaza $field con el valor $value", ({ field, value }) => {
    expect(accepts(validBody([municipality({ [field]: value })]))).toBe(false);
  });

  it.each([
    { what: "latitud 90,01", override: { latitude: 90.01 } },
    { what: "latitud −90,01", override: { latitude: -90.01 } },
    { what: "longitud 180,01", override: { longitude: 180.01 } },
    { what: "longitud −180,01", override: { longitude: -180.01 } },
  ])("rechaza $what", ({ override }) => {
    expect(accepts(validBody([municipality(override)]))).toBe(false);
  });

  it("acepta las coordenadas en el límite y fuera de España: no hay rectángulos", () => {
    expect(accepts(validBody([municipality({ latitude: 90, longitude: -180 })]))).toBe(true);
    expect(accepts(validBody([municipality({ latitude: -33.9, longitude: 151.2 })]))).toBe(true);
  });

  it("rechaza números que no son finitos, como llegan por la red (1e999 se lee como Infinity)", () => {
    for (const field of ["latitude", "longitude", "area_hectares"]) {
      const wire = `{"results":[${JSON.stringify(municipality()).replace(new RegExp(`"${field}":[^,}]+`), `"${field}":1e999`)}],"attribution":"x"}`;
      expect(accepts(JSON.parse(wire))).toBe(false);
    }
    expect(accepts(validBody([municipality({ latitude: Number.NaN })]))).toBe(false);
  });

  it.each([0, -1, -0.5, null])("rechaza un area_hectares de %s", (area) => {
    expect(accepts(validBody([municipality({ area_hectares: area })]))).toBe(false);
  });

  it("deja pasar los nombres como texto, sin interpretar marcado", () => {
    const parsed = suggestionListSchema.parse(validBody([municipality({ name: "<b>x</b>" })]));
    expect(parsed.results[0]?.name).toBe("<b>x</b>");
  });
});

describe("classifySuggestionFailure", () => {
  it("un límite superado lleva los segundos", () => {
    expect(classifySuggestionFailure(new ThrottledError(7))).toEqual({ kind: "throttled", retryAfterSeconds: 7 });
  });

  it.each([
    new HttpStatusError(400),
    new HttpStatusError(405),
    new HttpStatusError(500),
    new NetworkError(),
    new RequestTimeoutError(),
    new InvalidResponseError(),
  ])("%s es un error genérico", (error) => {
    expect(classifySuggestionFailure(error)).toEqual({ kind: "failed" });
  });

  it("un error que no se conoce se propaga para no esconder un fallo del código", () => {
    expect(() => classifySuggestionFailure(new RangeError("x"))).toThrow(RangeError);
  });
});
