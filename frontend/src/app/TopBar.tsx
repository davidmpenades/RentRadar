import type { Ref, RefObject } from "react";

import { es } from "../i18n/es";
import type { TopBarAction } from "../session/sessionState";
import { AccountDisclosure } from "./AccountDisclosure";
import { AppLink } from "./AppLink";
import { NotificationBell } from "./NotificationBell";

type TopBarProps = {
  action: TopBarAction;
  path: string;
  logoutPending: boolean;
  unreadCount: number | null;
  unreadAnnouncement: string;
  onNavigate: (path: string) => void;
  onLogout: () => void;
  loginRef?: Ref<HTMLAnchorElement>;
  accountButtonRef: RefObject<HTMLButtonElement | null>;
};

export function TopBar({
  action,
  path,
  logoutPending,
  unreadCount,
  unreadAnnouncement,
  onNavigate,
  onLogout,
  loginRef,
  accountButtonRef,
}: TopBarProps) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-ink/10 bg-white px-4">
      <AppLink
        to="/"
        onNavigate={onNavigate}
        className="inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-lg px-1 text-xl font-bold hover:bg-ink/6"
      >
        <img src="/icon.svg" alt="" width="36" height="36" />
        <span translate="no" className="sr-only min-[900px]:not-sr-only">
          {es.topBar.brand}
        </span>
      </AppLink>
      {action === "anonymous" && (
        <div className="flex items-center gap-2">
          <AppLink ref={loginRef} to="/login" onNavigate={onNavigate} className="btn btn-secondary">
            {es.topBar.login}
          </AppLink>
          <AppLink to="/register" onNavigate={onNavigate} className="btn btn-primary">
            {es.topBar.register}
          </AppLink>
        </div>
      )}
      {action === "account" && (
        <div className="flex items-center gap-2">
          <NotificationBell count={unreadCount} announcement={unreadAnnouncement} onNavigate={onNavigate} />
          {/* key: al cambiar de página el menú se monta de nuevo, cerrado */}
          <AccountDisclosure
            key={path}
            logoutPending={logoutPending}
            onNavigate={onNavigate}
            onLogout={onLogout}
            buttonRef={accountButtonRef}
          />
        </div>
      )}
    </header>
  );
}
