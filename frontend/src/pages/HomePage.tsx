import { useMemo, useRef, useState, type FormEvent, type MouseEvent } from "react";

import { isPlainLeftClick } from "../app/navigation";
import { es } from "../i18n/es";
import { homePlaceBridge } from "../landing/homeSearch";
import { CategoryChips } from "../search/CategoryChips";
import { clearFilters, setText, toggleCategory, type FilterState } from "../search/filters";
import { PlaceField } from "../search/PlaceField";
import type { PlaceSuggestion } from "../search/placeSearch";
import { TextSearchField } from "../search/TextSearchField";
import { usePlaceSuggestions } from "../search/usePlaceSuggestions";

type HomePageProps = {
  onNavigate: (path: string) => void;
  initialFilters?: FilterState;
};

export function HomePage({ onNavigate, initialFilters = clearFilters() }: HomePageProps) {
  const [filters, setFilters] = useState(initialFilters);
  const textRef = useRef<HTMLInputElement>(null);
  // El lugar que elige el visitante queda recordado para «Buscar»
  const [, rememberPlace] = useState<PlaceSuggestion | null>(null);
  const placeBridge = useMemo(() => homePlaceBridge(rememberPlace), []);
  const { state: placeState, dispatch: placeDispatch } = usePlaceSuggestions(placeBridge);

  const goToMap = (event: MouseEvent<HTMLAnchorElement>) => {
    if (!isPlainLeftClick(event)) return;
    event.preventDefault();
    onNavigate("/map");
  };
  // Sin esto, Intro en el campo recargaría la página con un envío nativo
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => event.preventDefault();

  return (
    <div className="h-full overflow-y-auto">
      <main className="flex flex-col gap-6 p-4">
        <h1 className="text-2xl font-bold text-balance">{es.home.title}</h1>
        <form role="search" onSubmit={handleSubmit} className="flex flex-col gap-3">
          <div className="flex flex-col gap-2">
            <h2 className="text-base font-bold">{es.home.whatTitle}</h2>
            <div className="flex items-center gap-2">
              <TextSearchField
                value={filters.text}
                onChange={(raw) => setFilters((current) => setText(current, raw))}
                onClear={() => setFilters((current) => setText(current, ""))}
                inputRef={textRef}
              />
            </div>
            <div
              role="group"
              aria-label={es.search.categories}
              className="flex min-w-0 items-center gap-2 overflow-x-auto py-1 [scrollbar-width:none] min-[900px]:[scrollbar-width:thin]"
            >
              <CategoryChips
                active={filters.category}
                onToggle={(slug) => setFilters((current) => toggleCategory(current, slug))}
              />
            </div>
          </div>
          <div className="flex flex-col gap-2">
            <h2 className="text-base font-bold">{es.home.whereTitle}</h2>
            <PlaceField state={placeState} placement="belowField" dispatch={placeDispatch} />
          </div>
        </form>
        <a href="/map" onClick={goToMap} className="btn btn-secondary self-start">
          {es.home.goToMap}
        </a>
      </main>
    </div>
  );
}
