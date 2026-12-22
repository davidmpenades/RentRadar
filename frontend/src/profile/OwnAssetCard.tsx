import type { OwnAsset } from "../api/ownAssets";
import { ownPhotoPath } from "../api/ownPhotoPath";
import { AppLink } from "../app/AppLink";
import { ownAssetPath } from "../app/route";
import { es } from "../i18n/es";
import { formatPrice } from "../i18n/format";
import { CategoryInitial } from "../ui/CategoryInitial";
import { hideOnError, showOnLoad } from "../ui/imageVisibility";

type OwnAssetCardProps = { asset: OwnAsset; onOpen: (path: string) => void };

// El texto del anuncio es de la cuenta pero se pinta siempre como texto de React, nunca como HTML
export function OwnAssetCard({ asset, onOpen }: OwnAssetCardProps) {
  const price = formatPrice(asset.price, asset.price_unit);
  const cover = asset.photos[0];
  return (
    <li className="border-b border-ink/10 last:border-b-0">
      {/* El anillo de foco va hacia dentro: la lista recorta por arriba */}
      <AppLink
        to={ownAssetPath(asset.public_id)}
        onNavigate={onOpen}
        className="flex min-h-11 gap-3 rounded-2xl py-3 focus-visible:outline-offset-[-2px] hover:bg-ink/4"
      >
        {/* La inicial va debajo: si la foto falla y se oculta, queda ella a la vista */}
        <div className="relative h-19 w-24 shrink-0 overflow-hidden rounded-xl">
          <CategoryInitial slug={asset.category_slug} className="size-full text-3xl" />
          {cover !== undefined && (
            <img
              src={ownPhotoPath(asset.public_id, cover.public_id, "thumb")}
              alt=""
              width={96}
              height={76}
              loading="lazy"
              decoding="async"
              onError={hideOnError}
              onLoad={showOnLoad}
              className="absolute inset-0 size-full object-cover"
            />
          )}
        </div>
        <div className="grid min-w-0 content-center justify-items-start gap-0.5">
          <p className="line-clamp-2 leading-tight font-semibold wrap-anywhere">
            <bdi>{asset.title}</bdi>
          </p>
          <p className="text-sm text-muted wrap-anywhere">{asset.category_name}</p>
          <p className="tabular-nums">
            <span className="font-bold text-accent">{price.amount}</span>&nbsp;/&nbsp;{price.unit}
          </p>
          {/* El estado va en texto y sin color propio: no depende de distinguir colores */}
          <p className="rounded-full border border-ink/20 px-2 text-sm font-semibold">{es.profile.status[asset.status]}</p>
        </div>
      </AppLink>
    </li>
  );
}
