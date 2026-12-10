import type { components } from "../api/schema.gen";
import { AppLink } from "../app/AppLink";
import { assetPath } from "../app/route";
import { formatPrice, formatRadius } from "../i18n/format";
import { es } from "../i18n/es";
import { categoryImage } from "./categoryImage";

type PublicAsset = components["schemas"]["PublicAsset"];

// El texto del anuncio es de un tercero: entra siempre como texto de React, nunca como HTML
export function AssetCard({ asset, onOpen }: { asset: PublicAsset; onOpen: (id: string) => void }) {
  const price = formatPrice(asset.price, asset.price_unit);
  return (
    <li className="border-b border-ink/10 last:border-b-0">
      {/* El anillo de foco va hacia dentro: la lista recorta por arriba */}
      <AppLink
        to={assetPath(asset.public_id)}
        onNavigate={() => onOpen(asset.public_id)}
        className="flex min-h-11 gap-3 rounded-2xl py-3 focus-visible:outline-offset-[-2px] hover:bg-ink/4"
      >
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
        <div className="grid min-w-0 content-center gap-0.5">
          <p className="line-clamp-2 leading-tight font-semibold wrap-anywhere">
            <bdi>{asset.title}</bdi>
          </p>
          <p className="text-sm text-muted wrap-anywhere">{asset.category_name}</p>
          <p className="flex items-center gap-1.5 text-sm text-muted">
            <svg
              aria-hidden="true"
              viewBox="0 0 16 16"
              className="size-4 shrink-0"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeDasharray="2.5 2"
            >
              <circle cx="8" cy="8" r="6.5" />
            </svg>
            {es.panel.radius.replace("{radius}", formatRadius(asset.privacy_radius))}
          </p>
          <p className="tabular-nums">
            <span className="font-bold text-accent">{price.amount}</span>&nbsp;/&nbsp;{price.unit}
          </p>
        </div>
      </AppLink>
    </li>
  );
}
