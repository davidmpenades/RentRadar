import { es } from "../i18n/es";
import { CATEGORY_CHIPS } from "./categories";

type CategoryChipsProps = {
  active: string | null;
  onToggle: (slug: string) => void;
};

function CheckIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      focusable="false"
      strokeWidth={3}
    >
      <path d="M5 12.5l4.5 4.5L19 7.5" />
    </svg>
  );
}

// Solo los chips: cada sitio pinta su propio grupo, con su etiqueta y sus medidas
export function CategoryChips({ active, onToggle }: CategoryChipsProps) {
  return CATEGORY_CHIPS.map((slug) => {
    const pressed = active === slug;
    return (
      <button
        key={slug}
        type="button"
        aria-pressed={pressed}
        onClick={() => onToggle(slug)}
        // Chrome no desplaza un chip que ya se ve en parte
        onFocus={(event) => event.currentTarget.scrollIntoView({ block: "nearest", inline: "nearest" })}
        className="chip"
      >
        {pressed && <CheckIcon />}
        {es.categories[slug]}
      </button>
    );
  });
}
