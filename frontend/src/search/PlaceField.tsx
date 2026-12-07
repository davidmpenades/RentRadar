import { useEffect, useLayoutEffect, useRef, type KeyboardEvent, type RefObject } from "react";

import { es } from "../i18n/es";
import { listBox } from "../map/listBox";
import { placeStatus, placeStatusText, type PlaceSearchState } from "./placeSearch";
import type { PlaceUserEvent } from "./usePlaceSuggestions";

type PlaceFieldProps = {
  state: PlaceSearchState;
  // La disposición que cambia el CSS a 900 px: de ella depende dónde cabe la lista
  layout: "narrow" | "wide";
  dispatch: (event: PlaceUserEvent) => void;
};

const LISTBOX_ID = "place-listbox";
const optionId = (index: number) => `place-option-${index}`;

const rectOf = (selector: string) => document.querySelector(selector)?.getBoundingClientRect() ?? null;

// Pone la lista donde cabe: lee los rectángulos al abrir y cuando cambia el tamaño de la zona o de la ventana, y escribe por style para no repintar la página
function useListBox(
  listRef: RefObject<HTMLDivElement | null>,
  optionsRef: RefObject<HTMLUListElement | null>,
  fieldRef: RefObject<HTMLDivElement | null>,
  layout: "narrow" | "wide",
  signature: string,
) {
  useLayoutEffect(() => {
    const list = listRef.current;
    const zoneElement = document.querySelector("[data-map-zone]");
    if (!list || !zoneElement) return;

    const place = () => {
      const field = fieldRef.current;
      if (!field) return;
      const chromeHeight = [...list.querySelectorAll("[data-place-chrome]")].reduce(
        (total, element) => total + element.getBoundingClientRect().height,
        0,
      );
      const box = listBox({
        layout,
        zone: zoneElement.getBoundingClientRect(),
        attribution: rectOf(".maplibregl-ctrl-attrib"),
        zoom: rectOf(".maplibregl-ctrl-top-right .maplibregl-ctrl-group"),
        field: field.getBoundingClientRect(),
        resultsCircle: rectOf('.fold-button[data-piece="panel"]'),
        chromeHeight,
      });
      list.style.top = `${box.top}px`;
      list.style.left = `${box.left}px`;
      list.style.width = `${box.right - box.left}px`;
      list.style.maxHeight = `${box.maxHeight}px`;
      if (optionsRef.current) optionsRef.current.style.maxHeight = `${box.optionsMaxHeight}px`;
    };

    place();
    const observer = new ResizeObserver(place);
    observer.observe(zoneElement);
    window.addEventListener("resize", place);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", place);
    };
    // La firma cambia cuando cambia lo que la lista pinta y, con ello, la altura de su cabecera y su pie
  }, [listRef, optionsRef, fieldRef, layout, signature]);
}

function PinIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className="pointer-events-none absolute start-3 top-1/2 size-5 -translate-y-1/2 text-muted"
    >
      <path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0113 0c0 5-6.5 11-6.5 11z" />
      <circle cx="12" cy="10" r="2.3" />
    </svg>
  );
}

function ClearIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
      className="size-6"
    >
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

export function PlaceField({ state, layout, dispatch }: PlaceFieldProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const fieldRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const optionsRef = useRef<HTMLUListElement>(null);

  const status = placeStatus(state);
  const statusText = status ? placeStatusText(status) : "";
  // Con resultados el número solo lo anuncia la región de estado; lo demás también se ve en la lista
  const visibleStatus = status && status.kind !== "count" ? statusText : "";
  const hasOptions = state.open && state.results.length > 0 && (state.phase === "results" || state.phase === "mapUnavailable");
  const showCitation = state.open && state.phase === "results" && state.results.length > 0;
  const activeId = hasOptions && state.activeIndex !== null ? optionId(state.activeIndex) : undefined;

  useListBox(listRef, optionsRef, fieldRef, layout, `${state.open}|${state.phase}|${state.results.length}`);

  // Con muchas opciones, la activa se mantiene a la vista dentro de la zona que se desplaza
  useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: "nearest" });
  }, [activeId]);

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      dispatch({ type: event.key === "ArrowDown" ? "arrowDown" : "arrowUp" });
    } else if (event.key === "Enter") {
      // Con un IME, Intro confirma la composición y no elige nada
      if (event.nativeEvent.isComposing) return;
      event.preventDefault();
      dispatch({ type: "enter" });
    } else if (event.key === "Escape" && state.open) {
      event.preventDefault();
      dispatch({ type: "close" });
    }
  };

  const thenFocusField = (event: PlaceUserEvent) => () => {
    dispatch(event);
    inputRef.current?.focus();
  };

  return (
    <div
      className="min-w-0 flex-1"
      onBlur={(event) => {
        // La lista se cierra cuando el foco sale del conjunto campo, «Borrar lugar» y lista
        if (!event.currentTarget.contains(event.relatedTarget)) dispatch({ type: "close" });
      }}
    >
      <label htmlFor="place-field" className="sr-only">
        {es.place.label}
      </label>
      <div ref={fieldRef} className="field-box">
        <PinIcon />
        <input
          ref={inputRef}
          id="place-field"
          type="text"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={state.open}
          aria-controls={hasOptions ? LISTBOX_ID : undefined}
          aria-activedescendant={activeId}
          value={state.text}
          onChange={(event) => dispatch({ type: "edited", raw: event.target.value })}
          onKeyDown={handleKeyDown}
          maxLength={64}
          autoComplete="off"
          spellCheck={false}
          enterKeyHint="search"
          placeholder={es.place.placeholder}
          className="field ps-11"
        />
        {state.text !== "" && (
          <button
            type="button"
            onClick={thenFocusField({ type: "clear" })}
            aria-label={es.place.clear}
            className="eye"
          >
            <ClearIcon />
          </button>
        )}
      </div>
      <div role="status" className="sr-only">
        {statusText}
      </div>
      {state.open && (
        // El ratón y el tacto no mueven el foco fuera del campo: así elegir no cierra la lista antes de tiempo
        <div
          ref={listRef}
          onMouseDown={(event) => event.preventDefault()}
          className="fixed z-[15] flex flex-col overflow-hidden rounded-xl border-2 border-muted bg-white shadow-lg"
        >
          {visibleStatus !== "" && (
            <div data-place-chrome className="flex min-h-11 items-center justify-between gap-2 px-3 py-1 text-sm text-ink">
              <span>{visibleStatus}</span>
              {state.phase === "failed" && (
                <button type="button" onClick={thenFocusField({ type: "retry" })} className="btn btn-secondary shrink-0 px-3">
                  {es.place.retry}
                </button>
              )}
            </div>
          )}
          {hasOptions && (
            <ul
              ref={optionsRef}
              id={LISTBOX_ID}
              role="listbox"
              // Un contenedor con desplazamiento entra en el orden de Tab; la lista se maneja desde el campo
              tabIndex={-1}
              aria-label={es.place.listLabel}
              className="min-h-0 overflow-y-auto overscroll-contain"
            >
              {state.results.map((result, index) => (
                <li
                  key={`${result.ine_code}-${index}`}
                  id={optionId(index)}
                  role="option"
                  aria-selected={state.activeIndex === index}
                  onClick={thenFocusField({ type: "choose", index })}
                  className="flex min-h-11 cursor-pointer items-center justify-between gap-2 px-3 py-1 text-ink aria-selected:bg-sky-button"
                >
                  <span className="min-w-0 truncate">{result.name}</span>
                  <span className="shrink-0 text-sm text-muted">{result.province}</span>
                </li>
              ))}
            </ul>
          )}
          {showCitation && (
            <p data-place-chrome className="border-t border-muted/30 px-3 py-1 text-xs text-muted">
              {state.attribution}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
