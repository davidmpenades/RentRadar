import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { assetClient } from "../api/createAsset";
import { AssetForm } from "../newAsset/AssetForm";
import { assetFormReducer, INITIAL_FORM, submission, submitAsset } from "../newAsset/assetFormState";
import { LocationPicker } from "../newAsset/LocationPicker";
import { INITIAL_LOCATION, locationReducer, type LocationAction } from "../newAsset/locationState";
import { profileAccess } from "../profile/profileState";
import { useSession } from "../session/SessionProvider";

type NewAssetPageProps = {
  path: string;
  onLeaveToLogin: (from: string) => void;
  onNavigate: (path: string, state?: unknown) => void;
};

export function NewAssetPage({ path, onLeaveToLogin, onNavigate }: NewAssetPageProps) {
  const { status } = useSession();
  const access = profileAccess(status);
  const [form, dispatch] = useReducer(assetFormReducer, INITIAL_FORM);
  const [location, dispatchLocation] = useReducer(locationReducer, INITIAL_LOCATION);
  // Con la página ya abierta, perder la sesión no la cierra: se perdería lo escrito
  const [entered, setEntered] = useState(false);
  if (access === "show" && !entered) setEntered(true);
  const sending = useRef(false);
  const mounted = useRef(true);
  const summaryRef = useRef<HTMLDivElement>(null);
  const placeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (access === "leave" && !entered) onLeaveToLogin(path);
  }, [access, entered, path, onLeaveToLogin]);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  // El resumen solo existe tras pintar los errores; sin campos marcados no se pinta
  useEffect(() => {
    if (form.attempt > 0) summaryRef.current?.focus();
  }, [form.attempt]);

  const changeLocation = useCallback((action: LocationAction) => {
    dispatchLocation(action);
    if (action.type === "chosen") dispatch({ type: "locationChanged" });
  }, []);

  const submit = () => {
    if (sending.current) return;
    const next = submission(form, location.point);
    if (next.kind === "busy") return;
    if (next.kind === "blocked") {
      dispatch({ type: "blocked", errors: next.errors });
      return;
    }
    sending.current = true;
    dispatch({ type: "submitted" });
    // Si la persona ya se fue a otra página, crear no la trae de vuelta
    const navigate = (to: string, state: unknown) => {
      if (mounted.current) onNavigate(to, state);
    };
    submitAsset({ client: assetClient, navigate, body: next.body }).then(
      (failure) => {
        sending.current = false;
        if (failure) dispatch({ type: "failed", failure });
      },
      () => {
        // No se escribe el error: el cuerpo lleva el punto exacto
        sending.current = false;
        dispatch({ type: "failed", failure: { code: "unrecognized" } });
      },
    );
  };

  if (!entered) return null;
  return (
    <AssetForm
      state={form}
      summaryRef={summaryRef}
      onEdit={(field, value) => dispatch({ type: "edited", field, value })}
      onSubmit={submit}
      onNavigate={onNavigate}
      location={
        <LocationPicker
          location={location}
          radius={Number(form.values.radius)}
          error={form.errors.location}
          attempt={form.attempt}
          inputRef={placeRef}
          dispatch={changeLocation}
        />
      }
    />
  );
}
