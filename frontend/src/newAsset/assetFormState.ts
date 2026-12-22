import type { CreateFailure, CreateOutcome, NewAsset } from "../api/createAsset";
import { JUST_CREATED_STATE } from "../app/navigation";
import { ownAssetPath } from "../app/route";
import { es } from "../i18n/es";
import type { GeoPoint } from "../map/geodesy";
import { formErrors, type FieldErrors, type FieldName } from "./fieldMessages";

export const RADII = [500, 1000, 2000] as const;
export const PRICE_UNITS = ["hour", "day", "week", "month"] as const;

export type FormValues = { category: string; title: string; description: string; price: string; priceUnit: string; radius: string };

export type FormState = {
  values: FormValues;
  errors: FieldErrors;
  general: string | null;
  // La causa que no es de ningún campo: red, sesión, tope…
  failure: CreateFailure | null;
  status: "editing" | "sending";
  // Sube con cada envío rechazado por sus campos: el resumen vuelve a recibir el foco
  attempt: number;
};

export type FormAction =
  | { type: "edited"; field: keyof FormValues; value: string }
  | { type: "locationChanged" }
  | { type: "blocked"; errors: FieldErrors }
  | { type: "submitted" }
  | { type: "failed"; failure: CreateFailure };

export const INITIAL_FORM: FormState = {
  values: { category: "", title: "", description: "", price: "", priceUnit: "day", radius: "1000" },
  errors: {},
  general: null,
  failure: null,
  status: "editing",
  attempt: 0,
};

const ERROR_FIELD: Record<keyof FormValues, FieldName> = {
  category: "category",
  title: "title",
  description: "description",
  price: "price",
  priceUnit: "price_unit",
  radius: "privacy_radius",
};

function without(errors: FieldErrors, field: FieldName): FieldErrors {
  const rest = { ...errors };
  delete rest[field];
  return rest;
}

export function assetFormReducer(state: FormState, action: FormAction): FormState {
  switch (action.type) {
    case "edited":
      return { ...state, values: { ...state.values, [action.field]: action.value }, errors: without(state.errors, ERROR_FIELD[action.field]) };
    case "locationChanged":
      return { ...state, errors: without(state.errors, "location") };
    case "blocked":
      return { ...state, errors: action.errors, general: null, failure: null, attempt: state.attempt + 1 };
    case "submitted":
      return { ...state, status: "sending", errors: {}, general: null, failure: null };
    case "failed": {
      if (action.failure.code !== "invalid_fields") return { ...state, status: "editing", failure: action.failure };
      const { errors, general } = formErrors(action.failure.fields ?? {});
      return { ...state, status: "editing", errors, general, attempt: state.attempt + 1 };
    }
  }
}

// Sin punto no se llega al servidor: los campos vacíos se señalan aquí para que se vean todos a la vez
function missingPointErrors({ category, title, description, price }: FormState["values"]): FieldErrors {
  const { errors } = es.newAsset;
  return {
    ...(category === "" && { category: errors.category.category_required }),
    ...(title.trim() === "" && { title: errors.title.title_required }),
    ...(description.trim() === "" && { description: errors.description.description_required }),
    ...(price.trim() === "" && { price: errors.price.price_required }),
    location: errors.location.location_required,
  };
}

// El servidor valida el resto; aquí solo se frena lo que no se puede construir: el alta sin ubicación
export function submission(
  state: FormState,
  point: GeoPoint | null,
): { kind: "send"; body: NewAsset } | { kind: "blocked"; errors: FieldErrors } | { kind: "busy" } {
  if (state.status === "sending") return { kind: "busy" };
  if (point === null) return { kind: "blocked", errors: missingPointErrors(state.values) };
  const { category, title, description, price, priceUnit, radius } = state.values;
  return {
    kind: "send",
    body: {
      category,
      title,
      description,
      // Como cadena: un número perdería los céntimos exactos
      price: price.trim().replace(",", "."),
      price_unit: priceUnit,
      privacy_radius: Number(radius),
      latitude: point.latitude,
      longitude: point.longitude,
    },
  };
}

type Submit = {
  client: { create(body: NewAsset): Promise<CreateOutcome> };
  navigate: (path: string, state: unknown) => void;
  body: NewAsset;
};

// Tras crear solo viaja el identificador: el punto no sale del cuerpo de la petición
export async function submitAsset({ client, navigate, body }: Submit): Promise<CreateFailure | null> {
  const outcome = await client.create(body);
  if (outcome.kind === "failed") return outcome.failure;
  navigate(ownAssetPath(outcome.publicId), JUST_CREATED_STATE);
  return null;
}
