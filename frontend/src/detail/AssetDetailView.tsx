import type { Ref } from "react";

import type { AssetDetail } from "../api/assetDetail";
import { es } from "../i18n/es";
import { formatPrice, formatRadius } from "../i18n/format";
import { CategoryImage } from "../ui/CategoryImage";
import type { ContactPresentation } from "./contact";
import { detailStatusText, type DetailView } from "./detailState";
import { PhotoCarousel } from "./PhotoCarousel";

type AssetDetailViewProps = {
  assetId: string;
  view: DetailView;
  contact: ContactPresentation;
  onClose: () => void;
  onRetry: () => void;
  onContact: () => void;
  onRetryContact: () => void;
  contactRef?: Ref<HTMLButtonElement>;
  sectionRef?: Ref<HTMLElement>;
  statusRef?: Ref<HTMLDivElement>;
  onKeyDown?: (event: { key: string }) => void;
};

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
type LoadedProps = {
  assetId: string;
  detail: AssetDetail;
  contact: ContactPresentation;
  onContact: () => void;
  onRetryContact: () => void;
  contactRef?: Ref<HTMLButtonElement>;
};

function Loaded({ assetId, detail, contact, onContact, onRetryContact, contactRef }: LoadedProps) {
  const price = formatPrice(detail.price, detail.price_unit);
  return (
    // Con contents la rejilla interior no cuenta y título, foto y datos se reparten en la exterior sin cambiar el orden del DOM
    <div className="min-[900px]:grid min-[900px]:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] min-[900px]:grid-rows-[auto_1fr] min-[900px]:gap-x-12">
      <h2 className="mb-4 font-display text-[clamp(1.75rem,1.2rem+2vw,2.5rem)] leading-[1.1] font-semibold tracking-[-0.02em] wrap-anywhere min-[900px]:col-start-2 min-[900px]:row-start-1">
        <bdi>{detail.title}</bdi>
      </h2>
      <div className="grid gap-6 min-[640px]:grid-cols-2 min-[900px]:contents">
        <div className="min-w-0 min-[900px]:col-start-1 min-[900px]:row-span-2 min-[900px]:row-start-1">
          {detail.photos.length > 0 ? (
            <PhotoCarousel
              assetId={assetId}
              title={detail.title}
              categorySlug={detail.category_slug}
              photos={detail.photos}
            />
          ) : (
            <div className="flex aspect-[4/3] items-center justify-center rounded-surface bg-neutral">
              <CategoryImage slug={detail.category_slug} className="size-full object-scale-down" />
            </div>
          )}
        </div>
        <div className="grid content-start gap-3 min-[900px]:col-start-2 min-[900px]:row-start-2 min-[900px]:self-start min-[900px]:rounded-surface min-[900px]:border min-[900px]:border-line min-[900px]:bg-surface min-[900px]:p-7">
          <p className="flex items-center gap-3">
            <CategoryImage slug={detail.category_slug} className="size-12 shrink-0 rounded-2xl object-cover" />
            <span className="wrap-anywhere text-muted">{detail.category_name}</span>
          </p>
          <p className="text-lg tabular-nums">
            <span className="font-bold text-accent">{price.amount}</span>&nbsp;/&nbsp;{price.unit}
          </p>
          <div className="grid justify-items-start gap-2">
            {/* aria-disabled y no disabled: el foco no se pierde al pulsarlo ni mientras se envía */}
            <button
              ref={contactRef}
              type="button"
              aria-disabled={contact.ariaDisabled}
              onClick={onContact}
              className="btn btn-primary"
            >
              {es.detail.contact.label}
            </button>
            {/* Siempre presente: un anuncio solo se produce si cambia su texto */}
            <div role="status" aria-live="polite" className="grid justify-items-start gap-2">
              {contact.message && <p className="wrap-anywhere">{contact.message}</p>}
              {contact.message && contact.canRetry && (
                <button type="button" onClick={onRetryContact} className="btn btn-secondary">
                  {es.detail.contact.retry}
                </button>
              )}
            </div>
          </div>
          <p className="text-sm text-muted">
            {es.detail.approximate.replace("{radius}", formatRadius(detail.privacy_radius))}
          </p>
          <p className="whitespace-pre-wrap wrap-anywhere">{detail.description}</p>
        </div>
      </div>
    </div>
  );
}

export function AssetDetailView({
  assetId,
  view,
  contact,
  onClose,
  onRetry,
  onContact,
  onRetryContact,
  contactRef,
  sectionRef,
  statusRef,
  onKeyDown,
}: AssetDetailViewProps) {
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
      <div className="mx-auto max-w-[75rem] px-4 pb-6">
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
        {view.kind === "loaded" && (
          <Loaded
            assetId={assetId}
            detail={view.detail}
            contact={contact}
            onContact={onContact}
            onRetryContact={onRetryContact}
            contactRef={contactRef}
          />
        )}
      </div>
    </section>
  );
}
