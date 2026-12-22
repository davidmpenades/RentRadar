import type { Ref } from "react";

import type { OwnAsset } from "../api/ownAssets";
import { ownPhotoPath } from "../api/ownPhotoPath";
import { es } from "../i18n/es";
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
