import { es } from "../i18n/es";
import { AppLink } from "./AppLink";

type BrandMarkProps = {
  onNavigate: (path: string) => void;
};

// Con texto ampliado el nombre cede ancho y se recorta: los controles de la derecha tienen prioridad
export function BrandMark({ onNavigate }: BrandMarkProps) {
  return (
    <AppLink
      to="/"
      onNavigate={onNavigate}
      className="inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-lg px-1 hover:bg-ink/6"
    >
      <svg viewBox="0 0 32 40" width="22" height="28" aria-hidden="true" focusable="false" className="shrink-0">
        <path
          className="fill-accent"
          d="M16 1C7.7 1 1 7.6 1 15.8 1 26.4 16 39 16 39s15-12.6 15-23.2C31 7.6 24.3 1 16 1Z"
        />
        <circle className="stroke-night" cx="16" cy="16" r="8.5" fill="none" strokeWidth="2.2" />
        <path className="fill-night" d="M16 16 16 7.5A8.5 8.5 0 0 1 24.5 16Z" />
      </svg>
      <span translate="no" className="min-w-0 truncate font-display text-base font-bold tracking-[-0.01em]">
        {es.topBar.brand}
      </span>
    </AppLink>
  );
}
