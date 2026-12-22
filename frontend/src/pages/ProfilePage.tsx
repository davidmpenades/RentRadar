import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { fetchOwnAssets } from "../api/ownAssets";
import { profileClient } from "../api/profile";
import { displayNameReducer, INITIAL_DISPLAY_NAME } from "../profile/displayNameState";
import { ownAssetsView, profileAccess, type OwnAssetsView } from "../profile/profileState";
import { ProfileView } from "../profile/ProfileView";
import { useSession } from "../session/SessionProvider";

const LOADING: OwnAssetsView = { kind: "loading" };

type ProfilePageProps = { onLeave: () => void; onLeaveToMap: () => void; onNavigate: (path: string) => void };

export function ProfilePage({ onLeave, onLeaveToMap, onNavigate }: ProfilePageProps) {
  const { status, email, expire, proposeDisplayName, endDisplayNameProposal } = useSession();
  const access = profileAccess(status);
  const [view, setView] = useState<OwnAssetsView>(LOADING);
  const [attempt, setAttempt] = useState(0);
  const statusRef = useRef<HTMLDivElement>(null);
  const skipInFlight = useRef(false);
  const [name, dispatchName] = useReducer(displayNameReducer, INITIAL_DISPLAY_NAME);
  const [nameAttempt, setNameAttempt] = useState(0);

  // Sin sesión se va a la entrada sin dejar el perfil en el historial
  useEffect(() => {
    if (access === "leave") onLeave();
  }, [access, onLeave]);

  // Una petición por visita y por reintento; al salir de la página o repetir se cancela la anterior
  useEffect(() => {
    if (access !== "show") return;
    const controller = new AbortController();
    fetchOwnAssets(controller.signal).then(
      (outcome) => {
        // Un resultado de una petición ya cancelada no puede cerrar ni cambiar nada
        if (controller.signal.aborted) return;
        const next = ownAssetsView(outcome);
        if (next.kind === "expired") expire();
        else setView(next);
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        setView({ kind: "error", failure: "unexpected" });
      },
    );
    return () => controller.abort();
  }, [access, attempt, expire]);

  // El alias se carga aparte de la lista de bienes: cada uno falla y se reintenta por su cuenta
  useEffect(() => {
    if (access !== "show") return;
    const controller = new AbortController();
    profileClient.getProfile(controller.signal).then(
      (outcome) => {
        if (controller.signal.aborted) return;
        if (outcome.kind === "expired") expire();
        else if (outcome.kind === "failed") dispatchName({ kind: "loadFailed", reason: outcome.reason });
        else dispatchName({ kind: "loaded", displayName: outcome.displayName });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        dispatchName({ kind: "loadFailed", reason: "request" });
      },
    );
    return () => controller.abort();
  }, [access, nameAttempt, expire]);

  const retryName = useCallback(() => {
    dispatchName({ kind: "loadStarted" });
    setNameAttempt((current) => current + 1);
  }, []);

  const saveName = useCallback(() => {
    dispatchName({ kind: "saveStarted" });
    profileClient.saveDisplayName(name.text).then(
      (outcome) => {
        switch (outcome.kind) {
          case "expired":
            expire();
            break;
          case "saved":
            dispatchName({ kind: "saved", displayName: outcome.displayName });
            // Decidir guardando cierra la propuesta y deja a la persona en su perfil
            endDisplayNameProposal();
            break;
          case "rejected":
            dispatchName({ kind: "rejected", code: outcome.code });
            break;
          case "throttled":
            dispatchName({ kind: "throttled", retryAfterSeconds: outcome.retryAfterSeconds });
            break;
          case "failed":
            dispatchName({ kind: "saveFailed", reason: outcome.reason });
            break;
        }
      },
      (error: unknown) => {
        console.error(error);
        dispatchName({ kind: "saveFailed", reason: "request" });
      },
    );
  }, [name.text, expire, endDisplayNameProposal]);

  // Sea cual sea el resultado, «Ahora no» cierra la propuesta y sigue al mapa: un fallo no debe retener a nadie
  const skip = useCallback(() => {
    if (skipInFlight.current || name.phase === "saving") return;
    skipInFlight.current = true;
    const finish = () => {
      skipInFlight.current = false;
      endDisplayNameProposal();
      onLeaveToMap();
    };
    profileClient.skipDisplayNameProposal().then(
      (outcome) => {
        if (outcome.kind === "expired") {
          skipInFlight.current = false;
          expire();
        } else finish();
      },
      (error: unknown) => {
        console.error(error);
        finish();
      },
    );
  }, [name.phase, expire, endDisplayNameProposal, onLeaveToMap]);

  const retry = useCallback(() => {
    setView(LOADING);
    setAttempt((current) => current + 1);
    statusRef.current?.focus();
  }, []);

  if (access !== "show" || email === null) return null;
  const displayName = {
    state: name,
    onTextChange: (text: string) => dispatchName({ kind: "edited", text }),
    onSave: saveName,
    onRetryLoad: retryName,
    onSkip: proposeDisplayName ? skip : undefined,
  };
  return <ProfileView email={email} displayName={displayName} view={view} onRetry={retry} onOpenAsset={onNavigate} statusRef={statusRef} />;
}
