import { useCallback, useEffect, useRef, useState } from "react";

import { fetchOwnAssets } from "../api/ownAssets";
import { ownAssetsView, profileAccess, type OwnAssetsView } from "../profile/profileState";
import { ProfileView } from "../profile/ProfileView";
import { useSession } from "../session/SessionProvider";

const LOADING: OwnAssetsView = { kind: "loading" };

export function ProfilePage({ onLeave }: { onLeave: () => void }) {
  const { status, email, expire } = useSession();
  const access = profileAccess(status);
  const [view, setView] = useState<OwnAssetsView>(LOADING);
  const [attempt, setAttempt] = useState(0);
  const statusRef = useRef<HTMLDivElement>(null);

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

  const retry = useCallback(() => {
    setView(LOADING);
    setAttempt((current) => current + 1);
    statusRef.current?.focus();
  }, []);

  if (access !== "show" || email === null) return null;
  return <ProfileView email={email} view={view} onRetry={retry} statusRef={statusRef} />;
}
