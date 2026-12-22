import type { ReactNode, Ref } from "react";

import { MAX_PHOTOS } from "../api/assetDetail";
import { AppLink } from "../app/AppLink";
import { es } from "../i18n/es";
import { formatPrice } from "../i18n/format";
import { ConfirmDialog } from "../ui/ConfirmDialog";
import { deleteNote, ownAssetProblem, ownAssetStatusText, type AssetTask, type OwnAssetState } from "./ownAssetState";
import { PhotoList } from "./PhotoList";
import { PublishSection } from "./PublishSection";

export type OwnAssetHandlers = {
  onNavigate: (path: string) => void;
  onRetry: () => void;
  onAskDelete: (photoId: string) => void;
  onCancelDelete: () => void;
  onConfirmDelete: () => void;
  onAskPublish: () => void;
  onCancelPublish: () => void;
  onConfirmPublish: () => void;
  onChoosePhoto: (file: File) => void;
};

type OwnAssetViewProps = OwnAssetHandlers & {
  state: OwnAssetState;
  statusRef: Ref<HTMLDivElement>;
  photosHeadingRef: Ref<HTMLHeadingElement>;
  photoListRef: Ref<HTMLUListElement>;
  publishHeadingRef: Ref<HTMLHeadingElement>;
  addInputRef: Ref<HTMLInputElement>;
  titleRef: Ref<HTMLHeadingElement>;
  // Cuántas fotos más caben, contando las que esperan en la cola
  slots: number;
  queue: ReactNode;
};

const PHOTOS_TITLE_ID = "own-asset-photos-title";
const IDLE: AssetTask = { kind: "idle" };

// Solo marcado: el acceso y las peticiones los decide la página. El texto del anuncio es de la cuenta y entra como texto de React
export function OwnAssetView({ state, statusRef, photosHeadingRef, photoListRef, publishHeadingRef, addInputRef, titleRef, slots, queue, ...handlers }: OwnAssetViewProps) {
  const { onNavigate, onRetry } = handlers;
  const asset = state.kind === "asset" ? state.asset : null;
  const task = state.kind === "asset" ? state.task : IDLE;
  const problem = ownAssetProblem(state);
  const noticeKind = state.kind === "asset" ? state.notice?.kind : undefined;
  const price = asset ? formatPrice(asset.price, asset.price_unit) : null;
  const confirmingDelete = task.kind === "confirmingDelete" ? task.photoId : null;
  const deleteIndex = asset && confirmingDelete ? asset.photos.findIndex((photo) => photo.public_id === confirmingDelete) : -1;
  const note = asset && deleteIndex !== -1 ? deleteNote({ index: deleteIndex, count: asset.photos.length, status: asset.status }) : null;
  const busy = task.kind !== "idle";
  return (
    // relative: los textos solo para lectores son absolutos y alargarían la página
    <div className="relative h-full overflow-y-auto">
      <main className="mx-auto flex max-w-[40rem] flex-col gap-6 p-4">
        {asset && (
          <AppLink to="/profile" onNavigate={onNavigate} className="inline-flex min-h-11 items-center self-start font-semibold underline underline-offset-4">
            {es.ownAsset.back}
          </AppLink>
        )}
        {/* Recibe el foco al pulsar «Reintentar»; la región de estado existe siempre para que sus cambios se anuncien */}
        <div ref={statusRef} tabIndex={-1} className="grid justify-items-start gap-2 outline-none!">
          <h1 ref={titleRef} tabIndex={-1} className="text-3xl font-bold text-balance wrap-anywhere outline-none!">{asset ? <bdi>{asset.title}</bdi> : es.ownAsset.title}</h1>
          <div role="status" aria-live="polite" className="text-muted">
            {ownAssetStatusText(state)}
          </div>
          {(state.kind === "error" || state.kind === "empty") && (
            <button type="button" onClick={onRetry} className="btn btn-primary mt-2">
              {es.ownAsset.retry}
            </button>
          )}
          {(state.kind === "notFound" || state.kind === "empty") && (
            <AppLink to="/profile" onNavigate={onNavigate} className="btn btn-secondary mt-2">
              {es.ownAsset.goToProfile}
            </AppLink>
          )}
        </div>
        {asset && price && (
          <>
            <div className="grid justify-items-start gap-1">
              <p className="text-sm text-muted wrap-anywhere">{asset.category_name}</p>
              <p className="tabular-nums">
                <span className="font-bold text-accent">{price.amount}</span>&nbsp;/&nbsp;{price.unit}
              </p>
              {/* El estado va en texto y sin color propio: no depende de distinguir colores */}
              <p className="rounded-full border border-ink/20 px-2 text-sm font-semibold">
                <span className="sr-only">{es.ownAsset.statusLabel}: </span>
                {es.profile.status[asset.status]}
              </p>
            </div>
            <section aria-labelledby={PHOTOS_TITLE_ID} className="flex flex-col gap-3">
              <h2 id={PHOTOS_TITLE_ID} ref={photosHeadingRef} tabIndex={-1} className="text-xl font-bold outline-none!">
                {es.ownAsset.photos.title}
              </h2>
              <p className="rounded-xl border border-line bg-surface p-3 text-sm">{es.ownAsset.photos.privacy}</p>
              <p className="text-muted">
                {es.ownAsset.photos.count.replace("{count}", String(asset.photos.length)).replace("{max}", String(MAX_PHOTOS))}
              </p>
              {asset.photos.length === 0 ? (
                <p>{es.ownAsset.photos.empty}</p>
              ) : (
                <PhotoList asset={asset} busy={busy} onDelete={handlers.onAskDelete} listRef={photoListRef} />
              )}
              <label
                aria-disabled={slots === 0}
                className="btn btn-primary relative self-start has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
              >
                {es.ownAsset.photos.add}
                <input
                  ref={addInputRef}
                  type="file"
                  accept="image/*"
                  disabled={slots === 0}
                  className="sr-only"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    // Se vacía para que elegir otra vez el mismo fichero vuelva a avisar
                    event.target.value = "";
                    if (file) handlers.onChoosePhoto(file);
                  }}
                />
              </label>
              {slots === 0 && <p className="text-muted">{es.ownAsset.photos.full}</p>}
              {queue}
              {noticeKind === "deleteFailed" && problem !== null && (
                <p role="alert" className="text-danger">
                  {problem}
                </p>
              )}
              <ConfirmDialog
                open={confirmingDelete !== null}
                title={es.ownAsset.photos.confirm.title}
                confirmLabel={es.ownAsset.photos.confirm.confirm}
                cancelLabel={es.ownAsset.photos.confirm.cancel}
                onConfirm={handlers.onConfirmDelete}
                onCancel={handlers.onCancelDelete}
              >
                <p>{es.ownAsset.photos.confirm.body}</p>
                {note !== null && <p className="font-semibold">{note}</p>}
              </ConfirmDialog>
            </section>
            <PublishSection
              asset={asset}
              task={task}
              problem={noticeKind === "publishFailed" ? problem : null}
              headingRef={publishHeadingRef}
              onNavigate={onNavigate}
              onAsk={handlers.onAskPublish}
              onCancel={handlers.onCancelPublish}
              onConfirm={handlers.onConfirmPublish}
            />
          </>
        )}
      </main>
    </div>
  );
}
