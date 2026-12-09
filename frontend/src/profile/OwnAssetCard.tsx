import type { OwnAsset } from "../api/ownAssets";
import { es } from "../i18n/es";
import { formatPrice } from "../i18n/format";
import { categoryImage } from "../panel/categoryImage";

// El texto del anuncio es de la cuenta pero se pinta siempre como texto de React, nunca como HTML
export function OwnAssetCard({ asset }: { asset: OwnAsset }) {
  const price = formatPrice(asset.price, asset.price_unit);
  return (
    <li className="flex gap-3 border-b border-ink/10 py-3 last:border-b-0">
      <img
        src={categoryImage(asset.category_slug)}
        alt=""
        width={72}
        height={72}
        loading="lazy"
        decoding="async"
        // Chrome pinta el icono de imagen rota aunque alt sea "" si la imagen tiene width y height: se oculta sin perder el hueco
        onError={(event) => {
          event.currentTarget.style.visibility = "hidden";
        }}
        onLoad={(event) => {
          event.currentTarget.style.visibility = "visible";
        }}
        className="size-18 shrink-0 rounded-2xl object-cover"
      />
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
    </li>
  );
}
