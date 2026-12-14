import type { FormEvent } from "react";

import { es } from "../i18n/es";
import {
  displayNameStatusText,
  isDisplayNameInvalid,
  isDisplayNameProblem,
  type DisplayNameState,
} from "./displayNameState";

export type DisplayNameFieldProps = {
  state: DisplayNameState;
  onTextChange: (text: string) => void;
  onSave: () => void;
  onRetryLoad: () => void;
  // Solo en la primera entrada: sin él no hay botón «Ahora no»
  onSkip?: () => void;
};

// Solo marcado: la carga y el guardado los decide la página
export function DisplayNameField({ state, onTextChange, onSave, onRetryLoad, onSkip }: DisplayNameFieldProps) {
  const saving = state.phase === "saving";
  const invalid = isDisplayNameInvalid(state);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Con el guardado en curso el botón solo lo parece: aria-disabled no impide el envío
    if (!saving) onSave();
  }

  return (
    <form noValidate onSubmit={submit} className={`flex flex-col gap-2 ${onSkip ? "[@media(max-height:26rem)]:gap-1" : ""}`}>
      <label htmlFor="display-name" className="text-sm text-muted">
        {es.profile.displayName.label}
      </label>
      {state.load === "ready" && (
        <>
          <input
            id="display-name"
            name="display_name"
            type="text"
            autoComplete="off"
            spellCheck={false}
            value={state.text}
            onChange={(event) => onTextChange(event.target.value)}
            readOnly={saving}
            aria-invalid={invalid || undefined}
            aria-describedby="display-name-help display-name-status"
            className="field w-full max-w-[400px]"
          />
          <p id="display-name-help" className="text-sm text-muted">
            {es.profile.displayName.help}
          </p>
        </>
      )}
      <p
        id="display-name-status"
        role="status"
        className={`min-h-5 text-sm ${isDisplayNameProblem(state) ? "text-danger" : "text-muted"}`}
      >
        {displayNameStatusText(state)}
      </p>
      {state.load === "ready" && (
        <div className="flex flex-wrap gap-2">
          <button type="submit" aria-disabled={saving || undefined} className="btn btn-primary min-h-11">
            {es.profile.displayName.save}
          </button>
          {onSkip && (
            <button type="button" onClick={onSkip} className="btn btn-secondary min-h-11">
              {es.profile.displayName.skip}
            </button>
          )}
        </div>
      )}
      {state.load === "failed" && (
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={onRetryLoad} className="btn btn-primary min-h-11">
            {es.profile.retry}
          </button>
        </div>
      )}
    </form>
  );
}
