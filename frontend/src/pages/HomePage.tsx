import { useCallback, useMemo, useRef, useState, type FormEvent } from "react";

import { AppLink } from "../app/AppLink";
import { SiteFooter } from "../app/SiteFooter";
import { es } from "../i18n/es";
import { HomeCover } from "../landing/HomeCover";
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

export function HomePage({ onNavigate, onSearch, initialFilters = clearFilters() }: HomePageProps) {
  const [filters, setFilters] = useState(initialFilters);
  const scrollRef = useRef<HTMLDivElement>(null);
  const sheetRef = useRef<HTMLDivElement>(null);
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
    <div ref={scrollRef} className="h-full overflow-y-auto">
      <main>
        <HomeCover scrollRef={scrollRef} sheetRef={sheetRef} />
        <div ref={sheetRef} className="relative z-2 rounded-t-[1.75rem] bg-sky p-7 min-[900px]:p-10">
          <div className="mx-auto flex max-w-[55rem] flex-col gap-6 rounded-[1.375rem] border border-line bg-surface p-5">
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
            <AppLink to="/map" onNavigate={onNavigate} className="btn btn-secondary self-start">
              {es.home.goToMap}
            </AppLink>
          </div>
        </div>
        <div className="mx-auto flex max-w-[40rem] flex-col gap-3 p-4 min-[900px]:py-8">
          <h2 className="text-xl font-bold">{es.home.demo.title}</h2>
          <p>{es.home.demo.intro}</p>
          <p>{es.home.demo.browse}</p>
          <p className="font-semibold">{es.home.demo.question}</p>
          <AppLink to="/register" onNavigate={onNavigate} className="btn btn-secondary self-start">
            {es.home.demo.createAccount}
          </AppLink>
        </div>
      </main>
      <SiteFooter onNavigate={onNavigate} />
    </div>
  );
}
