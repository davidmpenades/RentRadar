import type { PhotoFailure } from "../api/assetPhotos";
import type { OwnAsset } from "../api/ownAssets";
import type { FailureKind } from "../api/publicAssets";
import type { PublishFailure } from "../api/publishAsset";
import { isAssetId } from "../app/route";
import { es } from "../i18n/es";
import { photoMessage, waitText } from "../photos/photoMessages";

export type OwnAssetFailure = FailureKind | "unexpected";

// Lo que la persona está haciendo con el bien; solo una cosa a la vez
export type AssetTask =
  | { kind: "idle" }
  | { kind: "confirmingDelete"; photoId: string }
  | { kind: "deleting"; photoId: string }
  | { kind: "confirmingPublish" }
  | { kind: "publishing" };

// El resultado de la última tarea, hasta que se empiece otra
export type AssetNotice =
  // focusPhotoId: la foto que recibe el foco; sin ella, lo decide la pantalla
  | { kind: "deleted"; focusPhotoId: string | null; coverChanged: boolean }
  | { kind: "deleteFailed"; failure: PhotoFailure }
  | { kind: "published" }
  | { kind: "created" }
  | { kind: "publishFailed"; failure: PublishFailure };

export type OwnAssetState =
  | { kind: "loading" }
  | { kind: "empty" }
  | { kind: "notFound" }
  | { kind: "error"; failure: OwnAssetFailure }
  | { kind: "asset"; asset: OwnAsset; task: AssetTask; notice: AssetNotice | null };

export type OwnAssetAction =
  | { type: "retry" }
  | { type: "loaded"; assets: readonly OwnAsset[]; assetId: string; created?: boolean }
  | { type: "loadFailed"; failure: OwnAssetFailure }
  | { type: "photoAdded"; photo: OwnAsset["photos"][number] }
  | { type: "photosRefreshed"; assets: readonly OwnAsset[] }
  | { type: "deleteAsked"; photoId: string }
  | { type: "deleteCancelled" }
  | { type: "deleteConfirmed" }
  | { type: "deleteSucceeded" }
  | { type: "deleteFailed"; failure: PhotoFailure }
  | { type: "publishAsked" }
  | { type: "publishCancelled" }
  | { type: "publishConfirmed" }
  | { type: "publishSucceeded" }
  | { type: "publishFailed"; failure: PublishFailure };

// Un id que no es un UUID no existe: se dice sin pedir nada
export function initialOwnAssetState(assetId: string): OwnAssetState {
  return isAssetId(assetId) ? { kind: "loading" } : { kind: "notFound" };
}

// Solo se publica un bien en pausa y con al menos una foto
export function canPublish(asset: OwnAsset): boolean {
  return asset.status === "paused" && asset.photos.length > 0;
}

// La foto siguiente en el orden; sin ella (era la última) la pantalla elige otro destino
export function photoToFocusAfterDelete(photoIds: readonly string[], deletedId: string): string | null {
  const index = photoIds.indexOf(deletedId);
  return index === -1 ? null : (photoIds[index + 1] ?? null);
}

function loadedState(assets: readonly OwnAsset[], assetId: string, created: boolean): OwnAssetState {
  if (assets.length === 0) return { kind: "empty" };
  const asset = assets.find((candidate) => candidate.public_id === assetId);
  return asset ? { kind: "asset", asset, task: { kind: "idle" }, notice: created ? { kind: "created" } : null } : { kind: "notFound" };
}

function afterDelete(asset: OwnAsset, photoId: string): OwnAssetState & { kind: "asset" } {
  const ids = asset.photos.map((photo) => photo.public_id);
  const coverChanged = ids.length > 1 && ids[0] === photoId;
  return {
    kind: "asset",
    asset: { ...asset, photos: asset.photos.filter((photo) => photo.public_id !== photoId) },
    task: { kind: "idle" },
    notice: { kind: "deleted", focusPhotoId: photoToFocusAfterDelete(ids, photoId), coverChanged },
  };
}

export function ownAssetReducer(state: OwnAssetState, action: OwnAssetAction): OwnAssetState {
  switch (action.type) {
    case "loaded":
      return loadedState(action.assets, action.assetId, action.created === true);
    case "loadFailed":
      return { kind: "error", failure: action.failure };
    case "retry":
      return state.kind === "error" || state.kind === "empty" ? { kind: "loading" } : state;
  }
  if (state.kind !== "asset") return state;
  const { asset, task } = state;
  switch (action.type) {
    case "photoAdded":
      if (asset.photos.some((photo) => photo.public_id === action.photo.public_id)) return state;
      return { ...state, asset: { ...asset, photos: [...asset.photos, action.photo] } };
    case "photosRefreshed": {
      const fresh = action.assets.find((candidate) => candidate.public_id === asset.public_id);
      return fresh ? { ...state, asset: { ...asset, photos: fresh.photos } } : { kind: "notFound" };
    }
    case "deleteAsked":
      if (task.kind !== "idle" || !asset.photos.some((photo) => photo.public_id === action.photoId)) return state;
      return { ...state, task: { kind: "confirmingDelete", photoId: action.photoId }, notice: null };
    case "deleteCancelled":
      return task.kind === "confirmingDelete" ? { ...state, task: { kind: "idle" } } : state;
    case "deleteConfirmed":
      return task.kind === "confirmingDelete" ? { ...state, task: { kind: "deleting", photoId: task.photoId } } : state;
    case "deleteSucceeded":
      return task.kind === "deleting" ? afterDelete(asset, task.photoId) : state;
    case "deleteFailed":
      return task.kind === "deleting" ? { ...state, task: { kind: "idle" }, notice: { kind: "deleteFailed", failure: action.failure } } : state;
    case "publishAsked":
      if (task.kind !== "idle" || !canPublish(asset)) return state;
      return { ...state, task: { kind: "confirmingPublish" }, notice: null };
    case "publishCancelled":
      return task.kind === "confirmingPublish" ? { ...state, task: { kind: "idle" } } : state;
    case "publishConfirmed":
      return task.kind === "confirmingPublish" && canPublish(asset) ? { ...state, task: { kind: "publishing" } } : state;
    case "publishSucceeded":
      if (task.kind !== "publishing") return state;
      return { kind: "asset", asset: { ...asset, status: "active" }, task: { kind: "idle" }, notice: { kind: "published" } };
    case "publishFailed":
      return task.kind === "publishing" ? { ...state, task: { kind: "idle" }, notice: { kind: "publishFailed", failure: action.failure } } : state;
  }
}

// Lo que la región de estado anuncia; los fallos van aparte, en su aviso
export function ownAssetStatusText(state: OwnAssetState): string {
  switch (state.kind) {
    case "loading":
      return es.ownAsset.loading;
    case "empty":
      return es.ownAsset.empty;
    case "notFound":
      return es.ownAsset.notFound;
    case "error":
      return es.profile.errors[state.failure];
    case "asset": {
      if (state.task.kind === "deleting") return es.ownAsset.photos.deleting;
      if (state.task.kind === "publishing") return es.ownAsset.publish.publishing;
      const { notice } = state;
      if (notice?.kind === "created") return es.ownAsset.created;
      if (notice?.kind === "published") return es.ownAsset.publish.published;
      if (notice?.kind === "deleted") return notice.coverChanged ? es.ownAsset.photos.deletedCover : es.ownAsset.photos.deleted;
      return "";
    }
  }
}

// Los textos de las fotos sirven al borrar y a los fallos generales; los que hablan de subir fotos no valen al publicar
function publishProblem(failure: PublishFailure): string {
  const { errors } = es.ownAsset.publish;
  switch (failure.code) {
    case "photos_required":
    case "service_busy":
    case "forbidden":
    case "unrecognized":
      return errors[failure.code];
    case "throttled":
      return failure.retryAfterSeconds === undefined
        ? errors.throttledNoWait
        : errors.throttled.replace("{wait}", waitText(failure.retryAfterSeconds));
    default:
      return photoMessage({ code: failure.code }).text;
  }
}

export function ownAssetProblem(state: OwnAssetState): string | null {
  if (state.kind !== "asset") return null;
  const { notice } = state;
  if (notice?.kind === "deleteFailed") {
    // El texto genérico de las fotos habla de subir: al borrar se dice lo suyo
    return notice.failure.code === "unrecognized" ? es.ownAsset.photos.deleteUnrecognized : photoMessage(notice.failure).text;
  }
  if (notice?.kind === "publishFailed") return publishProblem(notice.failure);
  return null;
}

// La nota del diálogo de borrar: qué cambia además de quitar la foto
export function deleteNote(position: { index: number; count: number; status: OwnAsset["status"] }): string | null {
  const { confirm } = es.ownAsset.photos;
  if (position.count === 1) return position.status === "active" ? confirm.lastActive : confirm.last;
  return position.index === 0 ? confirm.cover : null;
}
