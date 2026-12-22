import type { Ref } from "react";

import type { OwnAsset } from "../api/ownAssets";
import { ownPhotoPath } from "../api/ownPhotoPath";
import { es } from "../i18n/es";
import { photoMessage } from "../photos/photoMessages";
import type { QueueItem } from "../photos/uploadQueue";
import { hideOnError, showOnLoad } from "../ui/imageVisibility";

type PhotoListProps = {
  asset: OwnAsset;
  // Con una tarea en curso los botones no hacen nada, pero siguen en el orden del teclado
  busy: boolean;
  onDelete: (photoId: string) => void;
  listRef: Ref<HTMLUListElement>;
};

// Las fotos son del propietario, también las de un bien en pausa: se piden por la lectura privada
export function PhotoList({ asset, busy, onDelete, listRef }: PhotoListProps) {
  const total = asset.photos.length;
  return (
    <ul ref={listRef}>
      {asset.photos.map((photo, index) => {
        const position = es.ownAsset.photos.position.replace("{n}", String(index + 1)).replace("{total}", String(total));
        return (
          <li key={photo.public_id} data-photo-id={photo.public_id} className="flex items-center gap-3 border-b border-ink/10 py-3 last:border-b-0">
            {/* El fondo neutro queda a la vista si la foto falla y se oculta */}
            <div className="relative h-19 w-24 shrink-0 overflow-hidden rounded-xl bg-neutral">
              <img
                src={ownPhotoPath(asset.public_id, photo.public_id, "thumb")}
                alt=""
                width={96}
                height={76}
                loading="lazy"
                decoding="async"
                onError={hideOnError}
                onLoad={showOnLoad}
                className="absolute inset-0 size-full object-cover"
              />
            </div>
            <div className="grid min-w-0 flex-1 justify-items-start gap-1">
              <p className="font-semibold">{position}</p>
              {index === 0 && (
                <p className="rounded-full bg-accent px-2 text-sm font-bold text-accent-ink">{es.ownAsset.photos.cover}</p>
              )}
            </div>
            <button
              type="button"
              aria-label={es.ownAsset.photos.deleteLabel.replace("{n}", String(index + 1)).replace("{total}", String(total))}
              aria-disabled={busy}
              onClick={() => onDelete(photo.public_id)}
              className="btn btn-secondary shrink-0"
            >
              {es.ownAsset.photos.delete}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

type UploadQueueListProps = {
  items: readonly QueueItem[];
  thumbUrl: (id: string) => string | undefined;
  // El fallo de la última comprobación, si lo hubo
  checkFailed: boolean;
  onRetry: (id: string) => void;
  onRemove: (id: string) => void;
  onCheck: (id: string) => void;
};

function statusText(item: QueueItem): string {
  const text = es.ownAsset.photos;
  switch (item.status) {
    case "queued":
      return text.queued;
    case "uploading":
      return text.uploading;
    case "uploaded":
      return text.uploaded;
    case "failed":
      return photoMessage(item.failure).text;
    case "unknown":
      return photoMessage({ code: "lost" }).text;
  }
}

// La región existe siempre: así los cambios de estado de cada foto se anuncian
export function UploadQueueList({ items, thumbUrl, checkFailed, onRetry, onRemove, onCheck }: UploadQueueListProps) {
  const text = es.ownAsset.photos;
  return (
    <div aria-live="polite">
      {items.length > 0 && (
        <ul aria-label={text.queueTitle}>
          {items.map((item, index) => {
            const n = String(index + 1);
            const url = thumbUrl(item.id);
            const action = item.status === "failed" ? photoMessage(item.failure).action : null;
            return (
              <li key={item.id} className="flex flex-wrap items-center gap-3 border-b border-ink/10 py-3 last:border-b-0">
                {url !== undefined && <img src={url} alt="" width={96} height={72} className="h-18 w-24 shrink-0 rounded-xl object-cover" />}
                <div className="grid min-w-40 flex-1 gap-1">
                  <p className="font-semibold">{text.queueItem.replace("{n}", n)}</p>
                  <p className={item.status === "failed" || item.status === "unknown" ? "text-danger" : "text-muted"}>{statusText(item)}</p>
                </div>
                {action === "signIn" && (
                  <a href="/login" target="_blank" rel="noopener" className="btn btn-secondary">
                    {text.signIn}
                  </a>
                )}
                {(action === "retry" || action === "wait" || action === "signIn") && (
                  <button type="button" aria-label={text.retryLabel.replace("{n}", n)} onClick={() => onRetry(item.id)} className="btn btn-secondary">
                    {text.retry}
                  </button>
                )}
                {item.status === "unknown" && (
                  <button type="button" aria-label={text.checkLabel.replace("{n}", n)} onClick={() => onCheck(item.id)} className="btn btn-secondary">
                    {text.check}
                  </button>
                )}
                {(item.status === "queued" || item.status === "failed") && (
                  <button type="button" aria-label={text.removeLabel.replace("{n}", n)} onClick={() => onRemove(item.id)} className="btn btn-secondary">
                    {text.remove}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {checkFailed && <p className="text-danger">{text.checkFailed}</p>}
    </div>
  );
}
