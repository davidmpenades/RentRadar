import type { FormEvent, ReactNode, Ref } from "react";

import { AppLink } from "../app/AppLink";
import { es } from "../i18n/es";
import { formatRadius } from "../i18n/format";
import { CATEGORY_CHIPS } from "../search/categories";
import { PRICE_UNITS, RADII, type FormState, type FormValues } from "./assetFormState";
import { failureMessage, FORM_FIELDS, type FieldName } from "./fieldMessages";

type AssetFormProps = {
  state: FormState;
  summaryRef: Ref<HTMLDivElement>;
  // La ubicación tiene su propio estado y su mapa
  location: ReactNode;
  onEdit: (field: keyof FormValues, value: string) => void;
  onSubmit: () => void;
  onNavigate: (path: string) => void;
};

const errorId = (field: FieldName) => `new-asset-${field}-error`;

export function AssetForm({ state, summaryRef, location, onEdit, onSubmit, onNavigate }: AssetFormProps) {
  const { values, errors, general, failure, status } = state;
  const text = es.newAsset;
  const sending = status === "sending";
  const problem = failure ? failureMessage(failure) : null;
  const failedFields = FORM_FIELDS.filter((field) => errors[field] !== undefined);

  const describe = (field: FieldName) => ({
    "aria-invalid": errors[field] !== undefined ? true : undefined,
    "aria-describedby": errors[field] !== undefined ? errorId(field) : undefined,
  });
  const error = (field: FieldName) =>
    errors[field] !== undefined && (
      <p id={errorId(field)} className="text-sm font-semibold text-danger">
        {errors[field]}
      </p>
    );

  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit();
  };

  return (
    // relative: los textos solo para lectores son absolutos y alargarían la página
    <div className="relative h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-4 p-4">
        <AppLink to="/profile" onNavigate={onNavigate} className="inline-flex min-h-11 items-center self-start font-semibold underline underline-offset-4">
          {es.ownAsset.back}
        </AppLink>
        <h1 className="text-3xl font-bold text-balance">{text.title}</h1>
        <p className="rounded-xl border border-line bg-surface p-3 text-sm">{text.privacy}</p>
        <form noValidate onSubmit={submit} className="flex flex-col gap-5">
          {(failedFields.length > 0 || general !== null) && (
            <div ref={summaryRef} tabIndex={-1} role="alert" className="grid gap-1 rounded-xl border border-danger p-3">
              <p className="font-semibold text-danger">{text.summary}</p>
              {general !== null && <p>{general}</p>}
              <ul>
                {failedFields.map((field) => (
                  <li key={field}>
                    {text.fields[field]}: {errors[field]}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <label className="grid gap-1">
            <span className="font-semibold">{text.fields.category}</span>
            <select className="field" value={values.category} onChange={(event) => onEdit("category", event.target.value)} {...describe("category")}>
              <option value="">{text.chooseCategory}</option>
              {CATEGORY_CHIPS.map((slug) => (
                <option key={slug} value={slug}>
                  {es.categories[slug]}
                </option>
              ))}
            </select>
            {error("category")}
          </label>
          <label className="grid gap-1">
            <span className="font-semibold">{text.fields.title}</span>
            <input className="field" value={values.title} autoComplete="off" onChange={(event) => onEdit("title", event.target.value)} {...describe("title")} />
            {error("title")}
          </label>
          <label className="grid gap-1">
            <span className="font-semibold">{text.fields.description}</span>
            <textarea className="field min-h-32 py-2" value={values.description} onChange={(event) => onEdit("description", event.target.value)} {...describe("description")} />
            {error("description")}
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="grid content-start gap-1">
              <span className="font-semibold">{text.fields.price}</span>
              <input className="field" inputMode="decimal" value={values.price} autoComplete="off" onChange={(event) => onEdit("price", event.target.value)} {...describe("price")} />
              {error("price")}
            </label>
            <label className="grid content-start gap-1">
              <span className="font-semibold">{text.fields.price_unit}</span>
              <select className="field" value={values.priceUnit} onChange={(event) => onEdit("priceUnit", event.target.value)} {...describe("price_unit")}>
                {PRICE_UNITS.map((unit) => (
                  <option key={unit} value={unit}>
                    {es.panel.priceUnit[unit]}
                  </option>
                ))}
              </select>
              {error("price_unit")}
            </label>
          </div>
          <fieldset className="grid gap-1" aria-describedby={errors.privacy_radius !== undefined ? errorId("privacy_radius") : undefined}>
            <legend className="font-semibold">{text.fields.privacy_radius}</legend>
            <p className="text-sm text-muted">{text.radiusHelp}</p>
            <div className="flex flex-wrap gap-4">
              {RADII.map((radius) => (
                <label key={radius} className="flex min-h-11 items-center gap-2">
                  <input type="radio" name="radius" className="size-5" value={radius} checked={values.radius === String(radius)} onChange={(event) => onEdit("radius", event.target.value)} />
                  {formatRadius(radius)}
                </label>
              ))}
            </div>
            {error("privacy_radius")}
          </fieldset>
          <fieldset className="grid gap-2">
            <legend className="font-semibold">{text.fields.location}</legend>
            {location}
          </fieldset>
          {problem && (
            <div role="alert" className="grid justify-items-start gap-2">
              <p className="text-danger">{problem.text}</p>
              {problem.action === "signIn" && (
                // En otra pestaña: aquí no se pierde nada de lo escrito
                <a href="/login" target="_blank" rel="noopener" className="btn btn-secondary">
                  {es.ownAsset.photos.signIn}
                </a>
              )}
              {problem.action !== "none" && (
                <button type="submit" className="btn btn-secondary">
                  {text.retry}
                </button>
              )}
            </div>
          )}
          <button type="submit" aria-disabled={sending} className="btn btn-primary btn-form">
            {sending ? text.sending : text.submit}
          </button>
        </form>
      </main>
    </div>
  );
}
