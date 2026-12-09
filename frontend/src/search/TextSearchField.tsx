import type { RefObject } from "react";

import { es } from "../i18n/es";

type TextSearchFieldProps = {
  value: string;
  onChange: (raw: string) => void;
  onClear: () => void;
  inputRef: RefObject<HTMLInputElement | null>;
};

const ICON = {
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeLinecap: "round",
  strokeLinejoin: "round",
  "aria-hidden": true,
  focusable: "false",
} as const;

function ClearIcon() {
  return (
    <svg {...ICON} strokeWidth={2} className="size-6">
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg {...ICON} strokeWidth={2} className="pointer-events-none absolute start-3 top-1/2 size-5 -translate-y-1/2 text-muted">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  );
}

export function TextSearchField({ value, onChange, onClear, inputRef }: TextSearchFieldProps) {
  // El botón pulsado desaparece al vaciar el campo: el foco pasa antes al campo
  const clearAndFocus = () => {
    onClear();
    inputRef.current?.focus();
  };

  return (
    <>
      <label htmlFor="filter-text" className="sr-only">
        {es.search.label}
      </label>
      <div className="field-box min-w-0 flex-1">
        <SearchIcon />
        <input
          ref={inputRef}
          id="filter-text"
          type="search"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          maxLength={64}
          autoComplete="off"
          spellCheck={false}
          enterKeyHint="search"
          placeholder={es.search.placeholder}
          className="field ps-11"
        />
        {value !== "" && (
          <button type="button" onClick={clearAndFocus} aria-label={es.search.clearText} className="eye">
            <ClearIcon />
          </button>
        )}
      </div>
    </>
  );
}
