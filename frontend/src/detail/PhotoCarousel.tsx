import { useEffect, useId, useRef, useState, type KeyboardEvent, type Ref } from "react";

import { es } from "../i18n/es";
import { CategoryImage } from "../ui/CategoryImage";
import {
  photoAlt,
  positionText,
  scrollBehaviorFor,
  slideLabel,
  slidesToLoad,
  stepSlide,
  unavailablePhotoText,
  visibleSlide,
} from "./carousel";
import { photoSources } from "./photoSources";

type Photo = { public_id: string; width: number; height: number };

type PhotoCarouselViewProps = {
  assetId: string;
  title: string;
  categorySlug: string;
  photos: readonly Photo[];
  visible: number;
  toLoad: ReadonlySet<number>;
  failed: ReadonlySet<number>;
  scrollerId: string;
  scrollerRef?: Ref<HTMLDivElement>;
  onScroll?: () => void;
  onKeyDown?: (event: KeyboardEvent<HTMLElement>) => void;
  onPrevious?: () => void;
  onNext?: () => void;
  onPhotoError?: (index: number) => void;
};

// Mismo ancho que la columna de la foto: 1,35/2,35 del ancho útil (sin márgenes ni hueco, hasta 1200 px) desde 900 px, la mitad desde 640 px y el ancho menos los márgenes en móvil
const SIZES =
  "(min-width: 900px) min(calc((100vw - 5rem) * 0.5745), 40.2rem), (min-width: 640px) min(50vw, 32rem), calc(100vw - 2rem)";

function Chevron({ direction }: { direction: "left" | "right" }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      className="size-4"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={direction === "left" ? "M10 3L5 8l5 5" : "M6 3l5 5-5 5"} />
    </svg>
  );
}

export function PhotoCarouselView({
  assetId,
  title,
  categorySlug,
  photos,
  visible,
  toLoad,
  failed,
  scrollerId,
  scrollerRef,
  onScroll,
  onKeyDown,
  onPrevious,
  onNext,
  onPhotoError,
}: PhotoCarouselViewProps) {
  const count = photos.length;
  const carousel = es.detail.carousel;
  return (
    // Las flechas con el foco dentro son una extensión del patrón de carrusel de las prácticas de autoría de ARIA
    <div
      role="region"
      aria-roledescription={carousel.roleDescription}
      aria-label={carousel.label}
      onKeyDown={onKeyDown}
      className="min-w-0"
    >
      <div
        id={scrollerId}
        ref={scrollerRef}
        tabIndex={-1}
        onScroll={onScroll}
        className="flex snap-x snap-mandatory overflow-x-auto overscroll-x-contain rounded-surface [scrollbar-width:none] motion-reduce:scroll-auto"
      >
        {photos.map((photo, index) => (
          <div
            key={photo.public_id}
            role="group"
            aria-roledescription={carousel.slideRoleDescription}
            aria-label={slideLabel(index + 1, count)}
            className="aspect-[4/3] w-full shrink-0 snap-center bg-neutral"
          >
            {toLoad.has(index) &&
              (failed.has(index) ? (
                <>
                  <CategoryImage slug={categorySlug} className="size-full object-scale-down" />
                  <span className="sr-only">{unavailablePhotoText(index + 1, count)}</span>
                </>
              ) : (
                <img
                  {...photoSources(assetId, photo)}
                  sizes={SIZES}
                  width={photo.width}
                  height={photo.height}
                  alt={photoAlt(index + 1, count, title)}
                  onError={() => onPhotoError?.(index)}
                  className="size-full object-contain"
                />
              ))}
          </div>
        ))}
      </div>
      {count > 1 && (
        <div className="mt-3 flex items-center justify-between gap-3">
          <button
            type="button"
            aria-label={carousel.previous}
            aria-controls={scrollerId}
            aria-disabled={visible === 0 || undefined}
            onClick={onPrevious}
            className="btn btn-secondary size-11 px-0"
          >
            <Chevron direction="left" />
          </button>
          <p aria-live="polite" aria-atomic="true" className="text-sm font-semibold tabular-nums">
            {positionText(visible + 1, count)}
          </p>
          <button
            type="button"
            aria-label={carousel.next}
            aria-controls={scrollerId}
            aria-disabled={visible === count - 1 || undefined}
            onClick={onNext}
            className="btn btn-secondary size-11 px-0"
          >
            <Chevron direction="right" />
          </button>
        </div>
      )}
    </div>
  );
}

type PhotoCarouselProps = {
  assetId: string;
  title: string;
  categorySlug: string;
  photos: readonly Photo[];
};

export function PhotoCarousel({ assetId, title, categorySlug, photos }: PhotoCarouselProps) {
  const count = photos.length;
  const scrollerId = useId();
  const scrollerRef = useRef<HTMLDivElement>(null);
  const frameRef = useRef(0);
  const visibleRef = useRef(0);
  const [visible, setVisible] = useState(0);
  const [loaded, setLoaded] = useState<ReadonlySet<number>>(() => slidesToLoad(new Set(), 0, count));
  const [failed, setFailed] = useState<ReadonlySet<number>>(() => new Set());

  useEffect(() => () => cancelAnimationFrame(frameRef.current), []);

  // La foto visible se lee del desplazamiento, una vez por fotograma
  const onScroll = () => {
    cancelAnimationFrame(frameRef.current);
    frameRef.current = requestAnimationFrame(() => {
      const scroller = scrollerRef.current;
      if (!scroller) return;
      const index = visibleSlide(scroller.scrollLeft, scroller.clientWidth, count);
      if (index === visibleRef.current) return;
      visibleRef.current = index;
      setVisible(index);
      setLoaded((previous) => slidesToLoad(previous, index, count));
    });
  };

  const step = (key: string) => {
    const scroller = scrollerRef.current;
    const next = stepSlide(visible, count, key);
    if (!scroller || next === null || next === visible) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    scroller.scrollTo({ left: next * scroller.clientWidth, behavior: scrollBehaviorFor(reduced) });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (stepSlide(visible, count, event.key) === null) return;
    event.preventDefault();
    step(event.key);
  };

  return (
    <PhotoCarouselView
      assetId={assetId}
      title={title}
      categorySlug={categorySlug}
      photos={photos}
      visible={visible}
      toLoad={loaded}
      failed={failed}
      scrollerId={scrollerId}
      scrollerRef={scrollerRef}
      onScroll={onScroll}
      onKeyDown={onKeyDown}
      onPrevious={() => step("ArrowLeft")}
      onNext={() => step("ArrowRight")}
      onPhotoError={(index) => setFailed((previous) => new Set(previous).add(index))}
    />
  );
}
