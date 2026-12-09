import { useCallback, useMemo, useRef, useState, type FormEvent, type MouseEvent } from "react";

import { isPlainLeftClick } from "../app/navigation";
import { SiteFooter } from "../app/SiteFooter";
import { es } from "../i18n/es";
import { CONTACT_URL } from "../landing/contact";
import { homePlaceBridge, placeWarningAfter, searchSubmission, type HomeSearch } from "../landing/homeSearch";
import { CategoryChips } from "../search/CategoryChips";
import { clearFilters, setText, toggleCategory, type FilterState } from "../search/filters";
import { PlaceField } from "../search/PlaceField";
import type { PlaceSuggestion } from "../search/placeSearch";
import { TextSearchField } from "../search/TextSearchField";
import { usePlaceSuggestions, type PlaceUserEvent } from "../search/usePlaceSuggestions";

type HomePageProps = {
  onNavigate: (path: string) => void;
  onSearch: (search: HomeSearch) => void;
  initialFilters?: FilterState;
};

const TILES = [1, 2, 3, 4, 5, 6, 7, 8];

export function HomePage({ onNavigate, onSearch, initialFilters = clearFilters() }: HomePageProps) {
  const [filters, setFilters] = useState(initialFilters);
  const textRef = useRef<HTMLInputElement>(null);
  const placeRef = useRef<HTMLInputElement>(null);
  // El lugar que elige el visitante queda recordado para «Buscar»
  const [remembered, rememberPlace] = useState<PlaceSuggestion | null>(null);
  const placeBridge = useMemo(() => homePlaceBridge(rememberPlace), []);
  const { state: placeState, dispatch: placeDispatch } = usePlaceSuggestions(placeBridge);
  // Cada intento bloqueado lleva un número nuevo, para que el aviso se vuelva a anunciar
  const [warned, setWarned] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const dispatchPlace = useCallback(
    (event: PlaceUserEvent) => {
      setWarned((current) => placeWarningAfter(current, event));
      placeDispatch(event);
    },
    [placeDispatch],
  );

  const goToMap = (event: MouseEvent<HTMLAnchorElement>) => {
    if (!isPlainLeftClick(event)) return;
    event.preventDefault();
    onNavigate("/map");
  };
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const submission = searchSubmission({ filters, placeState, remembered });
    if (submission.kind === "go") {
      onSearch(submission.search);
      return;
    }
    setWarned(true);
    setAttempt((current) => current + 1);
    placeRef.current?.focus();
  };

  return (
    <div className="h-full overflow-y-auto">
      <main>
        <div className="relative min-[900px]:px-4 min-[900px]:py-12">
          <div aria-hidden="true" className="home-collage">
            {TILES.map((tile) => (
              <div key={tile} className={`home-tile home-tile-${tile}`} />
            ))}
          </div>
          <div className="relative mx-auto flex flex-col min-[900px]:max-w-[40rem] gap-6 bg-white p-4 min-[900px]:rounded-surface min-[900px]:p-6 min-[900px]:shadow-glass">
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
                <PlaceField
                  state={placeState}
                  placement="belowField"
                  warning={warned && !placeState.chosen ? { message: es.home.placeWarning, attempt } : undefined}
                  inputRef={placeRef}
                  dispatch={dispatchPlace}
                />
              </div>
              <button type="submit" className="btn btn-primary btn-form">
                {es.home.search}
              </button>
            </form>
            <a href="/map" onClick={goToMap} className="btn btn-secondary self-start">
              {es.home.goToMap}
            </a>
          </div>
        </div>
        <div className="mx-auto flex max-w-[40rem] flex-col gap-3 p-4 min-[900px]:py-8">
          <h2 className="text-xl font-bold">{es.home.demo.title}</h2>
          <p>{es.home.demo.intro}</p>
          <p>{es.home.demo.browse}</p>
          <p className="font-semibold">{es.home.demo.question}</p>
          <a href={CONTACT_URL} rel="noreferrer" className="btn btn-secondary self-start">
            {es.home.demo.contact}
          </a>
        </div>
      </main>
      <SiteFooter />
    </div>
  );
}
