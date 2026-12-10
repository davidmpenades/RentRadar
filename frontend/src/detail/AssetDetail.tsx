import { useEffect, useRef, useState } from "react";

import { fetchAssetDetail } from "../api/assetDetail";
import { isAssetId } from "../app/route";
import { AssetDetailView } from "./AssetDetailView";
import { detailView, LOADING_VIEW, NOT_FOUND_VIEW, type DetailView } from "./detailState";

type AssetDetailProps = {
  assetId: string;
  onClose: () => void;
};

// Se monta con key={assetId}: otra ficha empieza de cero y la petición de la anterior se cancela al desmontar
export function AssetDetail({ assetId, onClose }: AssetDetailProps) {
  const [loaded, setLoaded] = useState<DetailView>(LOADING_VIEW);
  const [attempt, setAttempt] = useState(0);
  const sectionRef = useRef<HTMLElement>(null);
  const statusRef = useRef<HTMLDivElement>(null);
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
      onClose={onClose}
      onRetry={retry}
      sectionRef={sectionRef}
      statusRef={statusRef}
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    />
  );
}
