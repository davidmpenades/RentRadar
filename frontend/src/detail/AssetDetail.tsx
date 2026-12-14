import { useEffect, useReducer, useRef, useState } from "react";

import { fetchAssetDetail } from "../api/assetDetail";
import { messagingClient } from "../api/messaging";
import { loginPathFor } from "../app/returnAfterLogin";
import { assetPath, conversationPath, isAssetId } from "../app/route";
import { useSession } from "../session/SessionProvider";
import { settleUnexpected } from "../session/sessionState";
import { AssetDetailView } from "./AssetDetailView";
import { contactAction, contactOutcome, contactPresentation, contactReducer, INITIAL_CONTACT } from "./contact";
import { detailView, LOADING_VIEW, NOT_FOUND_VIEW, type DetailView } from "./detailState";

type AssetDetailProps = {
  assetId: string;
  onClose: () => void;
  onNavigate: (path: string, state?: unknown) => void;
};

// Se monta con key={assetId}: otra ficha empieza de cero y la petición de la anterior se cancela al desmontar
export function AssetDetail({ assetId, onClose, onNavigate }: AssetDetailProps) {
  const [loaded, setLoaded] = useState<DetailView>(LOADING_VIEW);
  const [attempt, setAttempt] = useState(0);
  const sectionRef = useRef<HTMLElement>(null);
  const statusRef = useRef<HTMLDivElement>(null);
  const contactRef = useRef<HTMLButtonElement>(null);
  const contactController = useRef<AbortController | null>(null);
  // El estado del reductor llega al siguiente pintado: dos pulsaciones en el mismo instante ven aún «sin enviar»
  const contactInFlight = useRef(false);
  const { status, expire } = useSession();
  const [contact, dispatchContact] = useReducer(contactReducer, INITIAL_CONTACT);
  // Un id que no es un UUID no existe: se dice sin pedirlo y sin ofrecer reintentar
  const requestable = isAssetId(assetId);

  useEffect(() => {
    sectionRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!requestable) return;
    const controller = new AbortController();
    fetchAssetDetail(assetId, controller.signal).then(
      (outcome) => setLoaded(detailView(outcome)),
      (error: unknown) => {
        // Cancelada al cerrar o al abrir otra: nadie espera ya el resultado
        if (controller.signal.aborted) return;
        console.error(error);
        setLoaded({ kind: "error", failure: "unexpected" });
      },
    );
    return () => controller.abort();
  }, [assetId, attempt, requestable]);

  // Al cerrar la ficha, un «Contactar» en curso ya no tiene a quién llevar
  useEffect(() => () => contactController.current?.abort(), []);

  const startContact = () => {
    const action = contactAction(status, contactInFlight.current);
    if (action === "ignore") return;
    // La ficha es pública: sin sesión se lleva a entrar y se vuelve a ella sin abrir nada
    if (action === "login") {
      onNavigate(loginPathFor(assetPath(assetId)));
      return;
    }
    const controller = new AbortController();
    contactController.current = controller;
    contactInFlight.current = true;
    dispatchContact({ type: "started" });
    const report = (error: unknown) => {
      if (!controller.signal.aborted) console.error(error);
    };
    void settleUnexpected(() => messagingClient.openConversation(assetId, controller.signal), report).then((outcome) => {
      if (controller.signal.aborted) return;
      contactInFlight.current = false;
      const result = contactOutcome(outcome);
      if (result.kind === "go") {
        onNavigate(conversationPath(result.conversationId));
      } else if (result.kind === "expired") {
        dispatchContact({ type: "settled" });
        expire();
        onNavigate(loginPathFor(assetPath(assetId)));
      } else {
        dispatchContact({ type: "failed", error: result.error });
      }
    });
  };

  // «Reintentar» desaparece al pulsarlo: el foco pasa antes al botón principal
  const retryContact = () => {
    contactRef.current?.focus();
    startContact();
  };

  // El botón pulsado desaparece al cambiar la vista: el foco pasa antes a la región de estado
  const retry = () => {
    statusRef.current?.focus();
    setLoaded(LOADING_VIEW);
    setAttempt((current) => current + 1);
  };

  return (
    <AssetDetailView
      assetId={assetId}
      view={requestable ? loaded : NOT_FOUND_VIEW}
      contact={contactPresentation(status, contact)}
      onClose={onClose}
      onRetry={retry}
      onContact={startContact}
      onRetryContact={retryContact}
      contactRef={contactRef}
      sectionRef={sectionRef}
      statusRef={statusRef}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    />
  );
}
