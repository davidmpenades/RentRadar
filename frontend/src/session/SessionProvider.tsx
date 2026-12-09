import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { SessionClient } from "../api/session";
import {
  authenticatedResult,
  dismissResult,
  loadSessionStatus,
  expiredResult,
  logoutResult,
  sessionAfterWhoAmI,
  settleUnexpected,
  type LogoutNoticeKind,
  type SessionSnapshot,
  type SessionStatus,
} from "./sessionState";

type FocusRequest = { target: "login" | "account" };

const UNKNOWN: SessionSnapshot = { status: "unknown" };
const ANONYMOUS: SessionSnapshot = { status: "anonymous" };

export type SessionContextValue = {
  status: SessionStatus;
  // Solo con la sesión abierta; la barra no lo pinta
  email: string | null;
  announcement: string;
  notice: LogoutNoticeKind | null;
  logoutPending: boolean;
  // Un objeto nuevo por petición, para que el mismo destino vuelva a enfocarse
  focusRequest: FocusRequest | null;
  logout: () => void;
  dismissNotice: () => void;
  markAuthenticated: (how: "loggedIn", email: string) => void;
  // La sesión ya no vale en el servidor: se olvida y se anuncia
  expire: () => void;
};

const SessionContext = createContext<SessionContextValue | null>(null);

type SessionProviderProps = {
  client: SessionClient;
  logError: (error: unknown) => void;
  children: ReactNode;
};

export function SessionProvider({ client, logError, children }: SessionProviderProps) {
  const [session, setSession] = useState<SessionSnapshot>(UNKNOWN);
  const [announcement, setAnnouncement] = useState("");
  const [notice, setNotice] = useState<LogoutNoticeKind | null>(null);
  const [logoutPending, setLogoutPending] = useState(false);
  const [focusRequest, setFocusRequest] = useState<FocusRequest | null>(null);
  // El estado llega en el siguiente render: un doble clic lo vería aún libre
  const logoutInFlight = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    void loadSessionStatus({ whoAmI: client.whoAmI, signal: controller.signal, logError }).then((result) => {
      if (result) setSession((current) => sessionAfterWhoAmI(current, result));
    });
    return () => controller.abort();
  }, [client, logError]);

  const logout = useCallback(() => {
    if (logoutInFlight.current) return;
    logoutInFlight.current = true;
    setLogoutPending(true);
    // Vaciar el aviso al empezar hace que un segundo fallo igual vuelva a anunciarse
    setNotice(null);
    setAnnouncement("");
    void settleUnexpected(client.logout, logError).then((outcome) => {
      const result = logoutResult(outcome);
      logoutInFlight.current = false;
      setLogoutPending(false);
      if (result.endsSession) setSession(ANONYMOUS);
      setNotice(result.notice);
      setAnnouncement(result.announcement ?? "");
      setFocusRequest({ target: result.focus });
    });
  }, [client, logError]);

  const dismissNotice = useCallback(() => {
    const result = dismissResult();
    setNotice(result.notice);
    setFocusRequest({ target: result.focus });
  }, []);

  const markAuthenticated = useCallback((how: "loggedIn", email: string) => {
    const result = authenticatedResult(how, email);
    setSession(result.session);
    setNotice(null);
    setAnnouncement(result.announcement);
  }, []);

  const expire = useCallback(() => {
    const result = expiredResult();
    setSession(result.session);
    setNotice(null);
    setAnnouncement(result.announcement);
  }, []);

  const status = session.status;
  const email = session.status === "authenticated" ? session.email : null;
  const value = useMemo(
    () => ({
      status,
      email,
      announcement,
      notice,
      logoutPending,
      focusRequest,
      logout,
      dismissNotice,
      markAuthenticated,
      expire,
    }),
    [status, email, announcement, notice, logoutPending, focusRequest, logout, dismissNotice, markAuthenticated, expire],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession necesita un SessionProvider");
  return value;
}
