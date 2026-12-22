import { describe, expect, it } from "vitest";

import type { OwnAsset } from "../api/ownAssets";
import type { PublishFailure } from "../api/publishAsset";
import { es } from "../i18n/es";
import {
  canPublish,
  deleteNote,
  initialOwnAssetState,
  ownAssetProblem,
  ownAssetReducer,
  ownAssetStatusText,
  photoToFocusAfterDelete,
  type OwnAssetAction,
  type OwnAssetState,
} from "./ownAssetState";

const ID = "0b8f3d1e-4a2c-4c3e-9d5f-6a7b8c9d0e1f";
const OTHER = "6f0c1d52-8c1a-4b7e-9f55-2f6c2f0b7a10";
const photoId = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`;
const photo = (n: number) => ({ public_id: photoId(n), width: 1600, height: 1200 });

const asset = (overrides: Partial<OwnAsset> = {}): OwnAsset => ({
  public_id: ID,
  title: "Kayak doble",
  category_slug: "kayak",
  category_name: "Kayak",
  price: "12.50",
  currency: "EUR",
  price_unit: "day",
  status: "paused",
  photos: [photo(1), photo(2), photo(3)],
  location_is_municipality_center: true,
  ...overrides,
});

function run(state: OwnAssetState, ...actions: OwnAssetAction[]): OwnAssetState {
  return actions.reduce(ownAssetReducer, state);
}

const loadedWith = (overrides: Partial<OwnAsset> = {}) =>
  run(initialOwnAssetState(ID), { type: "loaded", assets: [asset(overrides)], assetId: ID });

function assetState(state: OwnAssetState) {
  if (state.kind !== "asset") throw new Error(`Se esperaba el bien y es ${state.kind}`);
  return state;
}

describe("la carga", () => {
  it("empieza cargando si el id es un UUID", () => {
    expect(initialOwnAssetState(ID)).toEqual({ kind: "loading" });
  });

  it.each(["", "new", "no-es-un-uuid", ID.toUpperCase(), "../me", `${ID}/x`])(
    "con el id %j empieza en «no encontrado» sin pedir nada",
    (id) => {
      expect(initialOwnAssetState(id)).toEqual({ kind: "notFound" });
    },
  );

  it("con el bien en la lista, lo enseña sin tarea ni aviso", () => {
    expect(loadedWith()).toEqual({ kind: "asset", asset: asset(), task: { kind: "idle" }, notice: null });
  });

  it("busca el bien por su id público entre los de la cuenta", () => {
    const state = run(initialOwnAssetState(ID), {
      type: "loaded",
      assets: [asset({ public_id: OTHER, title: "Otro" }), asset({ title: "El mío" })],
      assetId: ID,
    });

    expect(assetState(state).asset.title).toBe("El mío");
  });

  it("un id que no está en la lista (de otra cuenta o inexistente) es «no encontrado»", () => {
    const state = run(initialOwnAssetState(OTHER), { type: "loaded", assets: [asset()], assetId: OTHER });

    expect(state).toEqual({ kind: "notFound" });
  });

  it("una cuenta sin bienes da la lista vacía", () => {
    expect(run(initialOwnAssetState(ID), { type: "loaded", assets: [], assetId: ID })).toEqual({ kind: "empty" });
  });

  it("un fallo de carga guarda el motivo y reintentar vuelve a cargar", () => {
    const failed = run(initialOwnAssetState(ID), { type: "loadFailed", failure: "network" });

    expect(failed).toEqual({ kind: "error", failure: "network" });
    expect(run(failed, { type: "retry" })).toEqual({ kind: "loading" });
  });

  it("reintentar también sale de la lista vacía", () => {
    expect(run({ kind: "empty" }, { type: "retry" })).toEqual({ kind: "loading" });
  });

  it("reintentar no tira lo que ya se enseña ni lo que no falló", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "retry" })).toBe(shown);
    expect(run({ kind: "notFound" }, { type: "retry" })).toEqual({ kind: "notFound" });
  });

  it("una carga que llega con el bien ya enseñado lo actualiza y suelta la tarea y el aviso", () => {
    const busy = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) });
    const reloaded = run(busy, { type: "loaded", assets: [asset({ title: "Nuevo título" })], assetId: ID });

    expect(reloaded).toEqual({ kind: "asset", asset: asset({ title: "Nuevo título" }), task: { kind: "idle" }, notice: null });
  });
});

describe("borrar una foto", () => {
  it("pedir borrar pide confirmación de esa foto y borra el aviso anterior", () => {
    const failed = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" }, { type: "deleteFailed", failure: { code: "network" } });
    const asked = run(failed, { type: "deleteAsked", photoId: photoId(2) });

    expect(assetState(asked)).toMatchObject({ task: { kind: "confirmingDelete", photoId: photoId(2) }, notice: null });
  });

  it("cancelar vuelve a la calma sin tocar las fotos", () => {
    const state = run(loadedWith(), { type: "deleteAsked", photoId: photoId(2) }, { type: "deleteCancelled" });

    expect(state).toEqual(loadedWith());
  });

  it("no se pide borrar una foto que no es del bien", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "deleteAsked", photoId: photoId(9) })).toBe(shown);
  });

  it("confirmar pasa a borrando; sin haberlo pedido, no hace nada", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "deleteConfirmed" })).toBe(shown);
    expect(assetState(run(shown, { type: "deleteAsked", photoId: photoId(2) }, { type: "deleteConfirmed" })).task).toEqual({
      kind: "deleting",
      photoId: photoId(2),
    });
  });

  it("mientras una borra o se confirma, no se acepta pedir otra: no hay dos borrados a la vez", () => {
    const asking = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) });
    const deleting = run(asking, { type: "deleteConfirmed" });

    expect(run(asking, { type: "deleteAsked", photoId: photoId(2) })).toBe(asking);
    expect(run(deleting, { type: "deleteAsked", photoId: photoId(2) })).toBe(deleting);
  });

  it("borrada una del medio: desaparece, el foco va a la siguiente y la portada no cambia", () => {
    const state = run(loadedWith(), { type: "deleteAsked", photoId: photoId(2) }, { type: "deleteConfirmed" }, { type: "deleteSucceeded" });

    expect(assetState(state).asset.photos.map((item) => item.public_id)).toEqual([photoId(1), photoId(3)]);
    expect(assetState(state)).toMatchObject({
      task: { kind: "idle" },
      notice: { kind: "deleted", focusPhotoId: photoId(3), coverChanged: false },
    });
  });

  it("borrada la portada con más fotos: la siguiente pasa a ser la primera y el aviso lo dice", () => {
    const state = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" }, { type: "deleteSucceeded" });

    expect(assetState(state).asset.photos[0]?.public_id).toBe(photoId(2));
    expect(assetState(state).notice).toEqual({ kind: "deleted", focusPhotoId: photoId(2), coverChanged: true });
  });

  it("borrada la última de la lista: no hay siguiente y el foco queda sin foto", () => {
    const state = run(loadedWith(), { type: "deleteAsked", photoId: photoId(3) }, { type: "deleteConfirmed" }, { type: "deleteSucceeded" });

    expect(assetState(state).notice).toEqual({ kind: "deleted", focusPhotoId: null, coverChanged: false });
  });

  it("borrada la única foto: queda sin fotos, la portada no «cambia» y el estado del bien no se toca", () => {
    for (const status of ["paused", "active"] as const) {
      const state = run(
        loadedWith({ photos: [photo(1)], status }),
        { type: "deleteAsked", photoId: photoId(1) },
        { type: "deleteConfirmed" },
        { type: "deleteSucceeded" },
      );

      expect(assetState(state).asset).toMatchObject({ photos: [], status });
      expect(assetState(state).notice).toEqual({ kind: "deleted", focusPhotoId: null, coverChanged: false });
    }
  });

  it("un borrado que falla deja la foto, guarda el motivo y permite volver a pedirlo", () => {
    const failure = { code: "service_busy" } as const;
    const state = run(loadedWith(), { type: "deleteAsked", photoId: photoId(2) }, { type: "deleteConfirmed" }, { type: "deleteFailed", failure });

    expect(assetState(state).asset.photos).toHaveLength(3);
    expect(assetState(state)).toMatchObject({ task: { kind: "idle" }, notice: { kind: "deleteFailed", failure } });
    expect(assetState(run(state, { type: "deleteAsked", photoId: photoId(2) })).task.kind).toBe("confirmingDelete");
  });

  it("un resultado que llega sin borrado en curso se ignora", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "deleteSucceeded" })).toBe(shown);
    expect(run(shown, { type: "deleteFailed", failure: { code: "network" } })).toBe(shown);
  });
});

describe("a qué foto va el foco tras borrar", () => {
  const ids = [photoId(1), photoId(2), photoId(3)];

  it("a la siguiente en el orden", () => {
    expect(photoToFocusAfterDelete(ids, photoId(1))).toBe(photoId(2));
    expect(photoToFocusAfterDelete(ids, photoId(2))).toBe(photoId(3));
  });

  it("a ninguna si era la última o la única: lo resuelve la pantalla", () => {
    expect(photoToFocusAfterDelete(ids, photoId(3))).toBeNull();
    expect(photoToFocusAfterDelete([photoId(1)], photoId(1))).toBeNull();
  });

  it("a ninguna si la foto no está", () => {
    expect(photoToFocusAfterDelete(ids, photoId(9))).toBeNull();
  });
});

describe("publicar", () => {
  it("solo se puede publicar un bien en pausa con al menos una foto", () => {
    expect(canPublish(asset())).toBe(true);
    expect(canPublish(asset({ photos: [] }))).toBe(false);
    expect(canPublish(asset({ status: "active" }))).toBe(false);
    expect(canPublish(asset({ status: "active", photos: [] }))).toBe(false);
  });

  it("con fotos, pedir publicar abre la confirmación", () => {
    expect(assetState(run(loadedWith(), { type: "publishAsked" })).task).toEqual({ kind: "confirmingPublish" });
  });

  it("sin fotos no se abre la confirmación ni hay nada que enviar", () => {
    const empty = loadedWith({ photos: [] });
    const asked = run(empty, { type: "publishAsked" });
    const confirmed = run(asked, { type: "publishConfirmed" });

    expect(asked).toBe(empty);
    expect(confirmed).toBe(empty);
  });

  it("con el bien activo no hay nada que publicar", () => {
    const active = loadedWith({ status: "active" });

    expect(run(active, { type: "publishAsked" })).toBe(active);
  });

  it("cancelar cierra la confirmación sin enviar", () => {
    expect(run(loadedWith(), { type: "publishAsked" }, { type: "publishCancelled" })).toEqual(loadedWith());
  });

  it("confirmar pasa a publicando, y solo tras pedirlo", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "publishConfirmed" })).toBe(shown);
    expect(assetState(run(shown, { type: "publishAsked" }, { type: "publishConfirmed" })).task).toEqual({ kind: "publishing" });
  });

  it("publicado: el bien pasa a activo, con aviso y sin tarea", () => {
    const state = run(loadedWith(), { type: "publishAsked" }, { type: "publishConfirmed" }, { type: "publishSucceeded" });

    expect(assetState(state)).toMatchObject({ asset: { status: "active" }, task: { kind: "idle" }, notice: { kind: "published" } });
    expect(assetState(state).asset.photos).toHaveLength(3);
  });

  it("un fallo deja el bien en pausa, guarda el motivo y permite volver a pedirlo", () => {
    const failure = { code: "photos_required" } as const;
    const state = run(loadedWith(), { type: "publishAsked" }, { type: "publishConfirmed" }, { type: "publishFailed", failure });

    expect(assetState(state)).toMatchObject({ asset: { status: "paused" }, task: { kind: "idle" }, notice: { kind: "publishFailed", failure } });
    expect(assetState(run(state, { type: "publishAsked" })).task.kind).toBe("confirmingPublish");
  });

  it("un resultado que llega sin publicación en curso se ignora", () => {
    const shown = loadedWith();

    expect(run(shown, { type: "publishSucceeded" })).toBe(shown);
    expect(run(shown, { type: "publishFailed", failure: { code: "network" } })).toBe(shown);
  });

  it("no se puede pedir publicar mientras se borra una foto", () => {
    const deleting = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" });

    expect(run(deleting, { type: "publishAsked" })).toBe(deleting);
  });

  it("las acciones de un bien no cambian los estados sin bien", () => {
    for (const state of [{ kind: "loading" }, { kind: "empty" }, { kind: "notFound" }, { kind: "error", failure: "server" }] as OwnAssetState[]) {
      expect(run(state, { type: "publishAsked" }, { type: "deleteAsked", photoId: photoId(1) }, { type: "publishSucceeded" })).toBe(state);
    }
  });
});

describe("el texto de la región de estado", () => {
  it("dice qué pasa en cada estado de carga", () => {
    expect(ownAssetStatusText({ kind: "loading" })).toBe(es.ownAsset.loading);
    expect(ownAssetStatusText({ kind: "empty" })).toBe(es.ownAsset.empty);
    expect(ownAssetStatusText({ kind: "notFound" })).toBe(es.ownAsset.notFound);
    expect(ownAssetStatusText({ kind: "error", failure: "timeout" })).toBe(es.profile.errors.timeout);
  });

  it("con el bien, calla salvo que haya algo en curso o recién hecho", () => {
    const shown = loadedWith();

    expect(ownAssetStatusText(shown)).toBe("");
    expect(ownAssetStatusText(run(shown, { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" }))).toBe(es.ownAsset.photos.deleting);
    expect(ownAssetStatusText(run(shown, { type: "publishAsked" }, { type: "publishConfirmed" }))).toBe(es.ownAsset.publish.publishing);
    expect(ownAssetStatusText(run(shown, { type: "publishAsked" }, { type: "publishConfirmed" }, { type: "publishSucceeded" }))).toBe(es.ownAsset.publish.published);
  });

  it("al borrar la portada avisa de que la siguiente lo es ahora", () => {
    const cover = run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" }, { type: "deleteSucceeded" });
    const middle = run(loadedWith(), { type: "deleteAsked", photoId: photoId(2) }, { type: "deleteConfirmed" }, { type: "deleteSucceeded" });

    expect(ownAssetStatusText(cover)).toBe(es.ownAsset.photos.deletedCover);
    expect(ownAssetStatusText(middle)).toBe(es.ownAsset.photos.deleted);
  });

  it("los fallos no van en la región de estado: tienen su propio aviso", () => {
    const failed = run(loadedWith(), { type: "publishAsked" }, { type: "publishConfirmed" }, { type: "publishFailed", failure: { code: "network" } });

    expect(ownAssetStatusText(failed)).toBe("");
    expect(ownAssetProblem(failed)).not.toBeNull();
  });
});

describe("el motivo de un fallo al borrar o publicar", () => {
  const publishFailed = (failure: PublishFailure) =>
    ownAssetProblem(run(loadedWith(), { type: "publishAsked" }, { type: "publishConfirmed" }, { type: "publishFailed", failure }));
  const deleteFailed = (code: "network" | "service_busy" | "throttled" | "unrecognized") =>
    ownAssetProblem(run(loadedWith(), { type: "deleteAsked", photoId: photoId(1) }, { type: "deleteConfirmed" }, { type: "deleteFailed", failure: { code } }));

  it("sin fallo no hay motivo", () => {
    expect(ownAssetProblem(loadedWith())).toBeNull();
    expect(ownAssetProblem({ kind: "loading" })).toBeNull();
  });

  it("publicar sin fotos tiene su texto", () => {
    expect(publishFailed({ code: "photos_required" })).toBe(es.ownAsset.publish.errors.photos_required);
  });

  it("los códigos que hablan de fotos subidas no salen al publicar", () => {
    expect(publishFailed({ code: "service_busy" })).toBe(es.ownAsset.publish.errors.service_busy);
    expect(publishFailed({ code: "forbidden" })).toBe(es.ownAsset.publish.errors.forbidden);
    expect(publishFailed({ code: "unrecognized" })).toBe(es.ownAsset.publish.errors.unrecognized);
  });

  it("la espera se dice en segundos al publicar, y sin ella el texto es genérico", () => {
    expect(publishFailed({ code: "throttled", retryAfterSeconds: 12 })).toBe(
      es.ownAsset.publish.errors.throttled.replace("{wait}", "12 s"),
    );
    expect(publishFailed({ code: "throttled" })).toBe(es.ownAsset.publish.errors.throttledNoWait);
  });

  it("sin red o sin sesión se reutilizan los textos de las fotos", () => {
    expect(publishFailed({ code: "network" })).toBe(es.photos.messages.network);
    expect(publishFailed({ code: "not_authenticated" })).toBe(es.photos.messages.not_authenticated);
  });

  it("al borrar se usan los textos de las fotos", () => {
    expect(deleteFailed("network")).toBe(es.photos.messages.network);
    expect(deleteFailed("service_busy")).toBe(es.photos.messages.service_busy);
  });

  it("un borrado fallido sin causa conocida no habla de subir la foto", () => {
    expect(deleteFailed("unrecognized")).toBe(es.ownAsset.photos.deleteUnrecognized);
    expect(deleteFailed("unrecognized")).not.toBe(es.photos.messages.unrecognized);
  });
});

describe("el aviso del diálogo de borrar", () => {
  it("una foto cualquiera no lleva nota", () => {
    expect(deleteNote({ index: 1, count: 3, status: "paused" })).toBeNull();
    expect(deleteNote({ index: 2, count: 3, status: "active" })).toBeNull();
  });

  it("la portada con más fotos avisa de que la siguiente pasará a serlo", () => {
    expect(deleteNote({ index: 0, count: 3, status: "paused" })).toBe(es.ownAsset.photos.confirm.cover);
  });

  it("la única foto de un bien en pausa avisa de que es la única", () => {
    expect(deleteNote({ index: 0, count: 1, status: "paused" })).toBe(es.ownAsset.photos.confirm.last);
  });

  it("la única foto de un bien activo avisa de que seguirá publicado sin fotos", () => {
    expect(deleteNote({ index: 0, count: 1, status: "active" })).toBe(es.ownAsset.photos.confirm.lastActive);
  });
});

describe("las fotos que llegan de la cola", () => {
  const shown = () => ownAssetReducer(initialOwnAssetState(ID), { type: "loaded", assets: [asset({ photos: [photo(1)] })], assetId: ID });
  const ids = (state: OwnAssetState) => (state.kind === "asset" ? state.asset.photos.map((item) => item.public_id) : null);

  it("una foto subida se añade al final, una sola vez", () => {
    const once = ownAssetReducer(shown(), { type: "photoAdded", photo: photo(2) });

    expect(ids(once)).toEqual([photoId(1), photoId(2)]);
    expect(ownAssetReducer(once, { type: "photoAdded", photo: photo(2) })).toBe(once);
  });

  it("sin bien cargado no hace nada", () => {
    const loading = initialOwnAssetState(ID);

    expect(ownAssetReducer(loading, { type: "photoAdded", photo: photo(2) })).toBe(loading);
  });

  it("comprobar recarga las fotos sin cambiar la tarea en curso", () => {
    const asking = ownAssetReducer(shown(), { type: "deleteAsked", photoId: photoId(1) });
    const refreshed = ownAssetReducer(asking, { type: "photosRefreshed", assets: [asset({ photos: [photo(1), photo(3)] })] });

    expect(ids(refreshed)).toEqual([photoId(1), photoId(3)]);
    expect(refreshed.kind === "asset" && refreshed.task.kind).toBe("confirmingDelete");
  });

  it("si el bien ya no está en la lista, no lo encuentra", () => {
    expect(ownAssetReducer(shown(), { type: "photosRefreshed", assets: [] })).toEqual({ kind: "notFound" });
  });
});

describe("un bien recién creado", () => {
  const loaded = (created: boolean) =>
    ownAssetReducer(initialOwnAssetState(ID), { type: "loaded", assets: [asset()], assetId: ID, created });

  it("lo anuncia al cargar", () => {
    expect(ownAssetStatusText(loaded(true))).toBe(es.ownAsset.created);
    expect(ownAssetStatusText(loaded(false))).toBe("");
  });
});
