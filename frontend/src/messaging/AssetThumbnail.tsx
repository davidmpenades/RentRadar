import type { Conversation } from "../api/messaging";
import { photoPath } from "../api/photoPath";
import { CategoryInitial } from "../ui/CategoryInitial";
import { hideOnError, showOnLoad } from "../ui/imageVisibility";

// La superficie con la inicial va debajo de la foto; sin bien, queda sola y sin letra
export function AssetThumbnail({ asset }: { asset: Conversation["asset"] }) {
  return (
    <div className="relative size-11 shrink-0 overflow-hidden rounded-xl">
      <CategoryInitial slug={asset?.category_slug ?? null} className="size-full text-lg" />
      {asset !== null && asset.photo_id !== null && (
        <img
          src={photoPath(asset.id, asset.photo_id, "thumb")}
          alt=""
          width={44}
          height={44}
          loading="lazy"
          decoding="async"
          onError={hideOnError}
          onLoad={showOnLoad}
          className="absolute inset-0 size-full object-cover"
        />
      )}
    </div>
  );
}
