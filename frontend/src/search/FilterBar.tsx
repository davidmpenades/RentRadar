import { useRef, type FormEvent, type ReactNode } from "react";

import { es } from "../i18n/es";
import { CategoryChips } from "./CategoryChips";
import { hasActiveFilters, type FilterState } from "./filters";
import { TextSearchField } from "./TextSearchField";

type FilterBarProps = {
  filters: FilterState;
  onToggleCategory: (slug: string) => void;
  onTextChange: (raw: string) => void;
  onSubmit: () => void;
  onClearText: () => void;
  onClearAll: () => void;
  // El campo «Dónde», que ocupa la última fila
  children?: ReactNode;
};

export function FilterBar({
  filters,
  onToggleCategory,
  onTextChange,
  onSubmit,
  onClearText,
  onClearAll,
  children,
}: FilterBarProps) {
  const fieldRef = useRef<HTMLInputElement>(null);
  // «Quitar filtros» desaparece al pulsarlo: el foco pasa antes al campo
  const clearAllAndFocus = () => {
    onClearAll();
    fieldRef.current?.focus();
  };
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit();
  };

  return (
    <div data-filter-bar className="flex h-40 shrink-0 flex-col py-1 min-[900px]:h-30 min-[900px]:pt-0">
      <div className="flex min-h-0 flex-1 flex-col min-[900px]:flex-row min-[900px]:items-center min-[900px]:gap-3">
        <form
          role="search"
          onSubmit={handleSubmit}
          className="flex shrink-0 items-center gap-2 px-3 min-[900px]:w-[400px]"
        >
          <TextSearchField value={filters.text} onChange={onTextChange} onClear={onClearText} inputRef={fieldRef} />
          {hasActiveFilters(filters) && (
            <button type="button" onClick={clearAllAndFocus} className="btn btn-secondary shrink-0 px-3">
              {es.search.clearAll}
            </button>
          )}
        </form>
        {/* Con scroll-px-3, el chip enfocado con Tab queda a 12 px del borde del grupo */}
        <div
          role="group"
          aria-label={es.search.categories}
          className="flex min-w-0 flex-1 items-center gap-2 overflow-x-auto scroll-px-3 px-3 py-1 [scrollbar-width:none] min-[900px]:[scrollbar-width:thin]"
        >
          <CategoryChips active={filters.category} onToggle={onToggleCategory} />
        </div>
      </div>
      <div data-place-row className="flex h-13 shrink-0 items-end px-3 min-[900px]:w-[400px]">
        {children}
      </div>
    </div>
  );
}
