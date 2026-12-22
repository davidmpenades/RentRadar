import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { assetPhotosClient } from "../api/assetPhotos";
import { fetchOwnAssets } from "../api/ownAssets";
import { publishAssetClient } from "../api/publishAsset";
import { isAssetId } from "../app/route";
import { initialOwnAssetState, ownAssetReducer } from "../ownAsset/ownAssetState";
import { OwnAssetView } from "../ownAsset/OwnAssetView";
import { UploadQueueList } from "../ownAsset/PhotoList";
import { createObjectUrlStore } from "../photos/objectUrls";
import { PhotoEditor } from "../photos/PhotoEditor";
import type { PreparedPhoto } from "../photos/photoPreparer";
import { initialQueue, nextToUpload, queueReducer, remainingSlots } from "../photos/uploadQueue";
import { keptPageAccess, profileAccess } from "../profile/profileState";
import { useSession } from "../session/SessionProvider";

type OwnAssetPageProps = {
  assetId: string;
  path: string;
  // Se llega desde el alta: se anuncia y el título recibe el foco
  justCreated: boolean;
  onLeaveToLogin: (from: string) => void;
  onNavigate: (path: string) => void;
};

// Se monta con key={assetId}: otro bien empieza de cero y lo que vuele de la anterior se cancela al desmontar
export function OwnAssetPage({ assetId, path, justCreated, onLeaveToLogin, onNavigate }: OwnAssetPageProps) {
  const { status, signedOut, expire } = useSession();
  // Para pedir datos hace falta sesión; para seguir en pantalla basta con no haber salido de ella
  const access = profileAccess(status);
  const [state, dispatch] = useReducer(ownAssetReducer, assetId, initialOwnAssetState);
  const pageAccess = keptPageAccess(status, { hasContent: state.kind === "asset", signedOut });
  const [attempt, setAttempt] = useState(0);
  const statusRef = useRef<HTMLDivElement>(null);
  const photosHeadingRef = useRef<HTMLHeadingElement>(null);
  const photoListRef = useRef<HTMLUListElement>(null);
  const publishHeadingRef = useRef<HTMLHeadingElement>(null);
  const mutationController = useRef<AbortController | null>(null);
  // El estado del reductor llega al siguiente pintado: dos pulsaciones en el mismo instante ven aún «sin enviar»
  const mutating = useRef(false);
  const addInputRef = useRef<HTMLInputElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const [queue, dispatchQueue] = useReducer(queueReducer, initialQueue);
  const [editing, setEditing] = useState<File | null>(null);
  const [checkFailed, setCheckFailed] = useState(false);
  // Los ficheros preparados viven fuera del estado de la cola, junto a sus URL de vista previa
  const prepared = useRef(new Map<string, PreparedPhoto>());
  const [urls] = useState(() =>
    createObjectUrlStore({ create: (blob) => URL.createObjectURL(blob), revoke: (url) => URL.revokeObjectURL(url) }),
  );
  const uploading = useRef(false);
  const lastQueueId = useRef(0);
  const uploadController = useRef<AbortController | null>(null);
  const requestable = isAssetId(assetId);

  // Sin sesión se va a entrar y se vuelve aquí, sin dejar la página en el historial
  useEffect(() => {
    if (pageAccess === "leave") onLeaveToLogin(path);
  }, [pageAccess, path, onLeaveToLogin]);

  // Una petición por visita y por reintento; al salir de la página o repetir se cancela la anterior
  useEffect(() => {
    if (access !== "show" || !requestable) return;
    const controller = new AbortController();
    fetchOwnAssets(controller.signal).then(
      (outcome) => {
        if (controller.signal.aborted) return;
        if (outcome.kind === "expired") expire();
        else if (outcome.kind === "failed") dispatch({ type: "loadFailed", failure: outcome.reason });
        else dispatch({ type: "loaded", assets: outcome.list.results, assetId, created: justCreated });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        console.error(error);
        dispatch({ type: "loadFailed", failure: "unexpected" });
      },
    );
    return () => controller.abort();
  }, [access, requestable, assetId, justCreated, attempt, expire]);

  // Al salir de la página, un borrado o una publicación en vuelo ya no tiene a quién avisar
  useEffect(() => () => mutationController.current?.abort(), []);

  useEffect(
    () => () => {
      uploadController.current?.abort();
      urls.releaseAll();
    },
    [urls],
  );

  const forget = useCallback(
    (id: string) => {
      prepared.current.delete(id);
      urls.release(id);
    },
    [urls],
  );

  // De una en una: la siguiente sale cuando el estado de la cola deja de tener una en curso
  useEffect(() => {
    const id = nextToUpload(queue);
    if (id === null || uploading.current) return;
    const photo = prepared.current.get(id);
    if (!photo) return;
    const controller = new AbortController();
    uploadController.current = controller;
    uploading.current = true;
    dispatchQueue({ type: "start", id });
    // El recorte ya va hecho: se envía la imagen entera
    assetPhotosClient.upload(assetId, photo, controller.signal).then(
      (outcome) => {
        uploading.current = false;
        if (controller.signal.aborted) return;
        if (outcome.kind === "uploaded") {
          const { publicId, width, height } = outcome.photo;
          forget(id);
          dispatch({ type: "photoAdded", photo: { public_id: publicId, width, height } });
          dispatchQueue({ type: "uploaded", id });
        } else if (outcome.kind === "unknown") dispatchQueue({ type: "lost", id });
        else dispatchQueue({ type: "failed", id, failure: outcome.failure });
      },
      (error: unknown) => {
        uploading.current = false;
        if (controller.signal.aborted) return;
        console.error(error);
        dispatchQueue({ type: "failed", id, failure: { code: "unrecognized" } });
      },
    );
  }, [queue, assetId, forget]);

  const serverPhotos = state.kind === "asset" ? state.asset.photos.length : 0;

  const queuePhoto = (photo: PreparedPhoto) => {
    setEditing(null);
    const id = String(++lastQueueId.current);
    prepared.current.set(id, photo);
    urls.set(id, photo.blob);
    dispatchQueue({ type: "add", ids: [id], serverPhotos });
  };

  const removeFromQueue = (id: string) => {
    forget(id);
    dispatchQueue({ type: "remove", id });
    addInputRef.current?.focus();
  };

  // La respuesta se perdió: la lista del servidor dice si la foto llegó a guardarse
  const checkUpload = (id: string) => {
    setCheckFailed(false);
    fetchOwnAssets().then(
      (outcome) => {
        if (outcome.kind === "expired") {
          expire();
          setCheckFailed(true);
        } else if (outcome.kind === "failed") setCheckFailed(true);
        else {
          dispatch({ type: "photosRefreshed", assets: outcome.list.results });
          removeFromQueue(id);
        }
      },
      (error: unknown) => {
        console.error(error);
        setCheckFailed(true);
      },
    );
  };

  // El destino del foco solo existe tras pintar el estado nuevo
  const notice = state.kind === "asset" ? state.notice : null;
  useEffect(() => {
    if (notice?.kind === "created") {
      titleRef.current?.focus();
    } else if (notice?.kind === "published") {
      publishHeadingRef.current?.focus();
    } else if (notice?.kind === "deleted") {
      const next = [...(photoListRef.current?.querySelectorAll<HTMLElement>("[data-photo-id]") ?? [])].find(
        (item) => item.dataset.photoId === notice.focusPhotoId,
      );
      // Sin foto siguiente, a «Añadir foto»; si la cola llena lo deshabilita, al título
      const input = addInputRef.current;
      const fallback = input && !input.disabled ? input : photosHeadingRef.current;
      (next?.querySelector("button") ?? fallback)?.focus();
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

  if (pageAccess !== "show") return null;
  return (
    <>
      <OwnAssetView
        state={state}
        addInputRef={addInputRef}
        titleRef={titleRef}
        slots={remainingSlots(queue, serverPhotos)}
        onChoosePhoto={setEditing}
        queue={
          <UploadQueueList
            items={queue.items}
            thumbUrl={(id) => urls.get(id)}
            checkFailed={checkFailed}
            onRetry={(id) => {
              dispatchQueue({ type: "retry", id });
              // El botón desaparece: el foco no debe perderse
              addInputRef.current?.focus();
            }}
            onRemove={removeFromQueue}
            onCheck={checkUpload}
          />
        }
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
      {editing && <PhotoEditor file={editing} onUse={queuePhoto} onChoose={setEditing} onClose={() => setEditing(null)} />}
    </>
  );
}
