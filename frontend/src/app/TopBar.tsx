import type { Ref, RefObject } from "react";

import { es } from "../i18n/es";
import type { TopBarAction } from "../session/sessionState";
import { AccountDisclosure } from "./AccountDisclosure";
import { AppLink } from "./AppLink";
import { BrandMark } from "./BrandMark";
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
    <header className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-line bg-sky px-3">
      <BrandMark onNavigate={onNavigate} />
      {action === "anonymous" && (
        <div className="flex items-center gap-2">
          <AppLink ref={loginRef} to="/login" onNavigate={onNavigate} className="btn btn-secondary px-3">
            {es.topBar.login}
          </AppLink>
          <AppLink to="/register" onNavigate={onNavigate} className="btn btn-primary px-3">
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
