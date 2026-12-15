import type { Conversation } from "../api/messaging";
import { photoPath } from "../api/photoPath";
import { categoryImage } from "../panel/categoryImage";
import { hideOnError, showOnLoad } from "../ui/imageVisibility";

// Si falla la foto entra la imagen de la categoría; si falla esta, se oculta. Sin bien, la de «Otros»
export function AssetThumbnail({ asset }: { asset: Conversation["asset"] }) {
  const categorySrc = categoryImage(asset?.category_slug ?? "other");
  const src = asset === null || asset.photo_id === null ? categorySrc : photoPath(asset.id, asset.photo_id, "thumb");
  return (
    <img
      src={src}
      alt=""
      width={44}
      height={44}
      loading="lazy"
      decoding="async"
      onError={(event) => {
        const image = event.currentTarget;
        if (src !== categorySrc && !image.src.endsWith(categorySrc)) {
          image.src = categorySrc;
          return;
        }
        hideOnError(event);
      }}
      onLoad={showOnLoad}
      className="size-11 shrink-0 rounded-lg object-cover"
    />
  );
}
