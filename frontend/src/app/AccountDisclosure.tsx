import type { RefObject } from "react";

import { es } from "../i18n/es";
import { AppLink } from "./AppLink";
import { useAccountMenu } from "./useAccountMenu";

type AccountDisclosureProps = {
  logoutPending: boolean;
  onNavigate: (path: string) => void;
  onLogout: () => void;
  buttonRef: RefObject<HTMLButtonElement | null>;
};

const OPTION = "flex min-h-11 w-full items-center px-4 text-left font-semibold hover:bg-ink/6";

// Disclosure y no menú ARIA: son un enlace y un botón, y Tab los recorre
export function AccountDisclosure({ logoutPending, onNavigate, onLogout, buttonRef }: AccountDisclosureProps) {
  const { open, containerRef, onBlur, toggle, optionActivated } = useAccountMenu(buttonRef);

  return (
    <div ref={containerRef} onBlur={onBlur} className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={toggle}
        aria-label={es.topBar.accountMenu}
        aria-expanded={open}
        aria-controls="account-menu"
        className="btn btn-secondary size-11 px-0"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" className="size-6">
          <circle cx="12" cy="8" r="4" />
          <path d="M4 21a8 8 0 0 1 16 0" />
        </svg>
      </button>
      <ul
        id="account-menu"
        hidden={!open}
        className="absolute top-full right-0 z-30 mt-2 w-48 rounded-2xl border border-line-strong bg-surface py-1 shadow-lg"
      >
        <li>
          <AppLink
            to="/profile"
            onNavigate={(path) => {
              optionActivated();
              onNavigate(path);
            }}
            className={OPTION}
          >
            {es.topBar.profile}
          </AppLink>
        </li>
        <li>
          <button
            type="button"
            onClick={() => {
              optionActivated();
              onLogout();
            }}
            aria-disabled={logoutPending || undefined}
            className={OPTION}
          >
            {es.topBar.logout}
          </button>
        </li>
      </ul>
    </div>
  );
}
