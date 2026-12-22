import { describe, expect, it, vi } from "vitest";

import type { CreateOutcome, NewAsset } from "../api/createAsset";
import { wasJustCreated } from "../app/navigation";
import { es } from "../i18n/es";
import { assetFormReducer, INITIAL_FORM, submission, submitAsset, type FormAction, type FormState } from "./assetFormState";

const ID = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const POINT = { latitude: 40.123456, longitude: -3.654321 };

const run = (...actions: FormAction[]): FormState => actions.reduce(assetFormReducer, INITIAL_FORM);
const filled = run(
  { type: "edited", field: "category", value: "kayak" },
  { type: "edited", field: "title", value: "Kayak doble" },
  { type: "edited", field: "description", value: "Un kayak de dos plazas en buen estado." },
  { type: "edited", field: "price", value: " 12,50 " },
);

describe("el envío del alta", () => {
  it("empieza con el radio de 1000 m y el precio por día", () => {
    expect(INITIAL_FORM.values).toMatchObject({ radius: "1000", priceUnit: "day", category: "" });
  });

  it("sin tocar el mapa se envía el centro del municipio, con el precio como cadena y coma a punto", () => {
    expect(submission(filled, POINT)).toEqual({
      kind: "send",
      body: {
        category: "kayak",
        title: "Kayak doble",
        description: "Un kayak de dos plazas en buen estado.",
        price: "12.50",
        price_unit: "day",
        privacy_radius: 1000,
        latitude: 40.123456,
        longitude: -3.654321,
      },
    });
  });

  it("sin municipio, los campos vacíos se señalan a la vez que la ubicación", () => {
    const { errors } = es.newAsset;
    const blank = run({ type: "edited", field: "title", value: "   " });

    expect(submission(blank, null)).toEqual({
      kind: "blocked",
      errors: {
        category: errors.category.category_required,
        title: errors.title.title_required,
        description: errors.description.description_required,
        price: errors.price.price_required,
        location: errors.location.location_required,
      },
    });
  });

  it("sin municipio no se envía y el campo lleva su mensaje", () => {
    const result = submission(filled, null);
    expect(result).toEqual({ kind: "blocked", errors: { location: es.newAsset.errors.location.location_required } });

    const state = assetFormReducer(filled, { type: "blocked", errors: { location: "x" } });
    expect(state).toMatchObject({ errors: { location: "x" }, attempt: 1, status: "editing" });
  });

  it("deja un único envío en vuelo", () => {
    const sending = assetFormReducer(filled, { type: "submitted" });

    expect(sending.status).toBe("sending");
    expect(submission(sending, POINT)).toEqual({ kind: "busy" });
  });

  it("un fallo conserva lo escrito y deja volver a enviar", () => {
    const state = run(
      { type: "edited", field: "title", value: "Kayak doble" },
      { type: "submitted" },
      { type: "failed", failure: { code: "network" } },
    );

    expect(state).toMatchObject({ status: "editing", failure: { code: "network" }, errors: {} });
    expect(state.values.title).toBe("Kayak doble");
  });

  it("los errores de campo se colocan en su campo y se borran al corregirlo", () => {
    const state = assetFormReducer(assetFormReducer(filled, { type: "submitted" }), {
      type: "failed",
      failure: { code: "invalid_fields", fields: { title: ["title_too_short"], price: ["price_invalid"] } },
    });

    expect(state.errors).toEqual({
      title: es.newAsset.errors.title.title_too_short,
      price: es.newAsset.errors.price.price_invalid,
    });
    expect(state.attempt).toBe(1);
    expect(assetFormReducer(state, { type: "edited", field: "title", value: "Otro" }).errors).toEqual({
      price: es.newAsset.errors.price.price_invalid,
    });
  });
});

describe("tras crear", () => {
  const client = (outcome: CreateOutcome) => ({ create: vi.fn(() => Promise.resolve(outcome)) });
  const body = (submission(filled, POINT) as { kind: "send"; body: NewAsset }).body;

  it("a la página del bien va solo el id: ni la dirección ni el estado llevan el punto", async () => {
    const navigate = vi.fn<(path: string, state: unknown) => void>();

    await submitAsset({ client: client({ kind: "created", publicId: ID }), navigate, body });

    expect(navigate.mock.calls).toEqual([[`/profile/assets/${ID}`, { justCreated: true }]]);
    expect(wasJustCreated(navigate.mock.calls[0]?.[1])).toBe(true);
    expect(JSON.stringify(navigate.mock.calls)).not.toMatch(/40\.123456|3\.654321/);
  });

  it("con un fallo no navega y lo devuelve", async () => {
    const navigate = vi.fn<(path: string, state: unknown) => void>();

    const result = await submitAsset({ client: client({ kind: "failed", failure: { code: "network" } }), navigate, body });

    expect(result).toEqual({ code: "network" });
    expect(navigate).not.toHaveBeenCalled();
  });

  it.each([null, undefined, "x", {}, { justCreated: "true" }])("%j no cuenta como recién creado", (state) => {
    expect(wasJustCreated(state)).toBe(false);
  });
});
