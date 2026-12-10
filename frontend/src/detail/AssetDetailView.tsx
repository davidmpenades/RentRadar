import type { Ref } from "react";

import type { AssetDetail } from "../api/assetDetail";
import { es } from "../i18n/es";
import { formatPrice, formatRadius } from "../i18n/format";
import { categoryImage } from "../panel/categoryImage";
import { detailStatusText, type DetailView } from "./detailState";

type AssetDetailViewProps = {
  view: DetailView;
  onClose: () => void;
  onRetry: () => void;
  sectionRef?: Ref<HTMLElement>;
  statusRef?: Ref<HTMLDivElement>;
  onKeyDown?: (event: { key: string }) => void;
};

// Chrome pinta el icono de imagen rota aunque alt sea "" si la imagen tiene tamaño: se oculta sin perder el hueco
function hideOnError(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "hidden";
}

function showOnLoad(event: { currentTarget: HTMLImageElement }) {
  event.currentTarget.style.visibility = "visible";
}

function CategoryImage({ slug, className }: { slug: string; className: string }) {
  return <img src={categoryImage(slug)} alt="" onError={hideOnError} onLoad={showOnLoad} className={className} />;
}

function CloseIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      className="size-4"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
    >
      <path d="M3 3l10 10M13 3L3 13" />
    </svg>
  );
}

// El texto del anuncio es de un tercero: entra siempre como texto de React, nunca como HTML
function Loaded({ detail }: { detail: AssetDetail }) {
  const price = formatPrice(detail.price, detail.price_unit);
  return (
    <>
      <h2 className="mb-4 text-2xl leading-tight font-semibold wrap-anywhere">
        <bdi>{detail.title}</bdi>
      </h2>
      <div className="grid gap-6 min-[640px]:grid-cols-2">
        <div className="flex aspect-[4/3] items-center justify-center rounded-surface bg-white">
          <CategoryImage slug={detail.category_slug} className="size-full object-scale-down" />
        </div>
        <div className="grid content-start gap-3">
          <p className="flex items-center gap-3">
            <CategoryImage slug={detail.category_slug} className="size-12 shrink-0 rounded-2xl object-cover" />
            <span className="wrap-anywhere text-muted">{detail.category_name}</span>
          </p>
          <p className="text-lg tabular-nums">
            <span className="font-bold text-accent">{price.amount}</span>&nbsp;/&nbsp;{price.unit}
          </p>
          <p className="text-sm text-muted">
            {es.detail.approximate.replace("{radius}", formatRadius(detail.privacy_radius))}
          </p>
          <p className="whitespace-pre-wrap wrap-anywhere">{detail.description}</p>
        </div>
      </div>
    </>
  );
}

export function AssetDetailView({ view, onClose, onRetry, sectionRef, statusRef, onKeyDown }: AssetDetailViewProps) {
  const status = detailStatusText(view);
  return (
    <section
      ref={sectionRef}
      aria-label={es.detail.label}
      tabIndex={-1}
      onKeyDown={onKeyDown}
      className="absolute inset-0 z-[18] overflow-y-auto bg-sky outline-none!"
    >
      <div className="sticky top-0 z-10 flex justify-end bg-sky p-2">
        <button type="button" aria-label={es.detail.close} onClick={onClose} className="btn btn-secondary size-11 px-0">
          <CloseIcon />
        </button>
      </div>
      <div className="mx-auto max-w-5xl px-4 pb-6">
        {/* Siempre presente: un anuncio solo se produce si cambia su texto */}
        <div ref={statusRef} role="status" aria-live="polite" tabIndex={-1} className="outline-none!">
          {status && <p className="text-lg font-semibold">{status}</p>}
          {view.kind === "error" && (
            <button type="button" onClick={onRetry} className="btn btn-primary mt-3">
              {es.detail.retry}
            </button>
          )}
          {view.kind === "notFound" && (
            <button type="button" onClick={onClose} className="btn btn-primary mt-3">
              {es.detail.backToMap}
            </button>
          )}
        </div>
        {view.kind === "loaded" && <Loaded detail={view.detail} />}
      </div>
    </section>
  );
}
