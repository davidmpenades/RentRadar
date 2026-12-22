import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { assetPhotosClient } from "../api/assetPhotos";
import { fetchOwnAssets } from "../api/ownAssets";
import { publishAssetClient } from "../api/publishAsset";
import { isAssetId } from "../app/route";
import { initialOwnAssetState, ownAssetReducer } from "../ownAsset/ownAssetState";
import { OwnAssetView } from "../ownAsset/OwnAssetView";
import { profileAccess } from "../profile/profileState";
import { useSession } from "../session/SessionProvider";

type OwnAssetPageProps = {
  assetId: string;
  path: string;
  onLeaveToLogin: (from: string) => void;
  onNavigate: (path: string) => void;
};

// Se monta con key={assetId}: otro bien empieza de cero y lo que vuele de la anterior se cancela al desmontar
export function OwnAssetPage({ assetId, path, onLeaveToLogin, onNavigate }: OwnAssetPageProps) {
  const { status, expire } = useSession();
  const access = profileAccess(status);
  const [state, dispatch] = useReducer(ownAssetReducer, assetId, initialOwnAssetState);
  const [attempt, setAttempt] = useState(0);
  const statusRef = useRef<HTMLDivElement>(null);
  const photosHeadingRef = useRef<HTMLHeadingElement>(null);
  const photoListRef = useRef<HTMLUListElement>(null);
  const publishHeadingRef = useRef<HTMLHeadingElement>(null);
  const mutationController = useRef<AbortController | null>(null);
  // El estado del reductor llega al siguiente pintado: dos pulsaciones en el mismo instante ven aún «sin enviar»
  const mutating = useRef(false);
  const requestable = isAssetId(assetId);

  // Sin sesión se va a entrar y se vuelve aquí, sin dejar la página en el historial
  useEffect(() => {
    if (access === "leave") onLeaveToLogin(path);
  }, [access, path, onLeaveToLogin]);

  // Una petición por visita y por reintento; al salir de la página o repetir se cancela la anterior
  useEffect(() => {
    if (access !== "show" || !requestable) return;
    const controller = new AbortController();
    fetchOwnAssets(controller.signal).then(
      (outcome) => {
        if (controller.signal.aborted) return;
        if (outcome.kind === "expired") expire();
        else if (outcome.kind === "failed") dispatch({ type: "loadFailed", failure: outcome.reason });
        else dispatch({ type: "loaded", assets: outcome.list.results, assetId });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        dispatch({ type: "loadFailed", failure: "unexpected" });
      },
    );
    return () => controller.abort();
  }, [access, requestable, assetId, attempt, expire]);

  // Al salir de la página, un borrado o una publicación en vuelo ya no tiene a quién avisar
  useEffect(() => () => mutationController.current?.abort(), []);

  // El destino del foco solo existe tras pintar el estado nuevo
  const notice = state.kind === "asset" ? state.notice : null;
  useEffect(() => {
    if (notice?.kind === "published") {
      publishHeadingRef.current?.focus();
    } else if (notice?.kind === "deleted") {
      const next = [...(photoListRef.current?.querySelectorAll<HTMLElement>("[data-photo-id]") ?? [])].find(
        (item) => item.dataset.photoId === notice.focusPhotoId,
      );
      (next?.querySelector("button") ?? photosHeadingRef.current)?.focus();
    }
  }, [notice]);

  const retry = useCallback(() => {
    dispatch({ type: "retry" });
    setAttempt((current) => current + 1);
    statusRef.current?.focus();
  }, []);

  // Las peticiones salen de la pulsación y no de un efecto: StrictMode repetiría un efecto y mandaría dos veces
  const confirmDelete = useCallback(() => {
    if (state.kind !== "asset" || state.task.kind !== "confirmingDelete" || mutating.current) return;
    const { photoId } = state.task;
    const controller = new AbortController();
    mutationController.current = controller;
    mutating.current = true;
    dispatch({ type: "deleteConfirmed" });
    assetPhotosClient.remove(assetId, photoId, controller.signal).then(
      (outcome) => {
        mutating.current = false;
        if (controller.signal.aborted) return;
        dispatch(outcome.kind === "deleted" ? { type: "deleteSucceeded" } : { type: "deleteFailed", failure: outcome.failure });
      },
      (error: unknown) => {
        mutating.current = false;
        if (controller.signal.aborted) return;
        console.error(error);
        dispatch({ type: "deleteFailed", failure: { code: "unrecognized" } });
      },
    );
  }, [state, assetId]);

  const confirmPublish = useCallback(() => {
    if (state.kind !== "asset" || state.task.kind !== "confirmingPublish" || mutating.current) return;
    const controller = new AbortController();
    mutationController.current = controller;
    mutating.current = true;
    dispatch({ type: "publishConfirmed" });
    publishAssetClient.publish(assetId, controller.signal).then(
      (outcome) => {
        mutating.current = false;
        if (controller.signal.aborted) return;
        dispatch(outcome.kind === "published" ? { type: "publishSucceeded" } : { type: "publishFailed", failure: outcome.failure });
      },
      (error: unknown) => {
        mutating.current = false;
        if (controller.signal.aborted) return;
        console.error(error);
        dispatch({ type: "publishFailed", failure: { code: "unrecognized" } });
      },
    );
  }, [state, assetId]);

  if (access !== "show") return null;
  return (
    <OwnAssetView
      state={state}
      statusRef={statusRef}
      photosHeadingRef={photosHeadingRef}
      photoListRef={photoListRef}
      publishHeadingRef={publishHeadingRef}
      onNavigate={onNavigate}
      onRetry={retry}
      onAskDelete={(photoId) => dispatch({ type: "deleteAsked", photoId })}
      onCancelDelete={() => dispatch({ type: "deleteCancelled" })}
      onConfirmDelete={confirmDelete}
      onAskPublish={() => dispatch({ type: "publishAsked" })}
      onCancelPublish={() => dispatch({ type: "publishCancelled" })}
      onConfirmPublish={confirmPublish}
    />
  );
}
