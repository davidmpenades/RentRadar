import { useCallback, useEffect, useRef, useSyncExternalStore } from "react";

import { useFreeZoneTop } from "../map/useFreeZoneTop";
import { connectionNoticeVisible } from "../messaging/channelLifecycle";
import { useMessaging } from "../messaging/MessagingProvider";
import type { HomeSearch } from "../landing/homeSearch";
import { HomePage } from "../pages/HomePage";
import { LegalPage } from "../pages/LegalPage";
import { LoginPage } from "../pages/LoginPage";
import { MapPage } from "../pages/MapPage";
import { MessagesPage } from "../pages/MessagesPage";
import { NewAssetPage } from "../pages/NewAssetPage";
import { OwnAssetPage } from "../pages/OwnAssetPage";
import { PrivacyPage } from "../pages/PrivacyPage";
import { ProfilePage } from "../pages/ProfilePage";
import { RegisterPage } from "../pages/RegisterPage";
import { useSession } from "../session/SessionProvider";
import { topBarAction } from "../session/sessionState";
import { ConnectionNotice } from "./ConnectionNotice";
import { LogoutNotice } from "./LogoutNotice";
import { closeConversationAction, closeDetailAction, FROM_MAP_STATE, wasJustCreated, type AppNavigator } from "./navigation";
import { NotFoundPage } from "./NotFoundPage";
import { leaveAfterLogin, loginPathFor, proposalSurvives } from "./returnAfterLogin";
import { assetIdOf, assetPath, movesFocusToZone, ownAssetIdOf, resolveRoute, type Route } from "./route";
import { launchSearch, type SearchHandoff } from "./searchHandoff";
import { TopBar } from "./TopBar";

type AppShellProps = {
  navigator: AppNavigator;
  handoff: SearchHandoff;
};

type PageProps = {
  route: Route;
  path: string;
  detailId: string | null;
  ownAssetId: string | null;
  justCreated: boolean;
  handoff: SearchHandoff;
  onOpenAsset: (id: string) => void;
  onCloseAsset: () => void;
  onLeaveToMap: () => void;
  onLeaveAfterLogin: () => void;
  onLeaveToLogin: () => void;
  onLeaveToLoginFrom: (from: string) => void;
  onCloseConversation: () => void;
  onNavigate: (path: string, state?: unknown) => void;
  onSearch: (search: HomeSearch) => void;
};

function Page({
  route,
  path,
  detailId,
  ownAssetId,
  justCreated,
  handoff,
  onOpenAsset,
  onCloseAsset,
  onLeaveToMap,
  onLeaveAfterLogin,
  onLeaveToLogin,
  onLeaveToLoginFrom,
  onCloseConversation,
  onNavigate,
  onSearch,
}: PageProps) {
  if (route === "home") return <HomePage onNavigate={onNavigate} onSearch={onSearch} />;
  if (route === "notFound") return <NotFoundPage />;
  if (route === "register" || route === "redirectToRegister") return <RegisterPage onLeave={onLeaveToMap} onNavigate={onNavigate} />;
  if (route === "login" || route === "redirectToLogin") return <LoginPage onLeave={onLeaveAfterLogin} onNavigate={onNavigate} />;
  if (route === "legal" || route === "redirectToLegal") return <LegalPage onNavigate={onNavigate} />;
  if (route === "privacy" || route === "redirectToPrivacy") return <PrivacyPage />;
  if (route === "profile" || route === "redirectToProfile") {
    return <ProfilePage onLeave={onLeaveToLogin} onLeaveToMap={onLeaveToMap} onNavigate={onNavigate} />;
  }
  if (route === "newAsset" || route === "redirectToNewAsset") {
    return <NewAssetPage path={path} onLeaveToLogin={onLeaveToLoginFrom} onNavigate={onNavigate} />;
  }
  if (route === "ownAsset" || route === "redirectToOwnAsset") {
    return (
      <OwnAssetPage
        key={ownAssetId}
        assetId={ownAssetId ?? ""}
        path={path}
        justCreated={justCreated}
        onLeaveToLogin={onLeaveToLoginFrom}
        onNavigate={onNavigate}
      />
    );
  }
  if (route === "messages" || route === "redirectToMessages") {
    return (
      <MessagesPage
        route="messages"
        path={path}
        onLeaveToLogin={onLeaveToLoginFrom}
        onCloseConversation={onCloseConversation}
        onNavigate={onNavigate}
      />
    );
  }
  if (route === "conversation" || route === "redirectToConversation") {
    return (
      <MessagesPage
        route="conversation"
        path={path}
        onLeaveToLogin={onLeaveToLoginFrom}
        onCloseConversation={onCloseConversation}
        onNavigate={onNavigate}
      />
    );
  }
  return (
    <MapPage
      handoff={handoff}
      detailId={detailId}
      onOpenAsset={onOpenAsset}
      onCloseAsset={onCloseAsset}
      onNavigate={onNavigate}
    />
  );
}

export function AppShell({ navigator, handoff }: AppShellProps) {
  const path = useSyncExternalStore(navigator.subscribe, navigator.getPath);
  const session = useSession();
  const messaging = useMessaging();
  const loginRef = useRef<HTMLAnchorElement>(null);
  const accountButtonRef = useRef<HTMLButtonElement>(null);
  const zoneRef = useRef<HTMLDivElement>(null);
  const shownPath = useRef(path);
  // replace y no navigate: Atrás no debe volver al formulario
  const leaveToMap = useCallback(() => navigator.replace("/map"), [navigator]);
  // Tras entrar se vuelve al destino válido de la dirección de entrada; sin él, al mapa
  const { proposeDisplayName, endDisplayNameProposal } = session;
  const leaveAfterLoginTo = useCallback(() => {
    // Sin propuesta en el destino, la bandera se apaga ya: no debe esperar a un cambio de ruta
    if (!leaveAfterLogin(navigator, proposeDisplayName)) endDisplayNameProposal();
  }, [navigator, proposeDisplayName, endDisplayNameProposal]);
  const leaveToLogin = useCallback(() => navigator.replace("/login"), [navigator]);
  // La mensajería recuerda a dónde volver: el destino viaja en la dirección de entrada
  const leaveToLoginFrom = useCallback((from: string) => navigator.replace(loginPathFor(from)), [navigator]);
  // El estado marca que se llegó desde el mapa: cerrar puede volver atrás sin añadir entradas
  const openAsset = useCallback((id: string) => navigator.navigate(assetPath(id), FROM_MAP_STATE), [navigator]);
  const closeAsset = useCallback(() => {
    if (closeDetailAction(navigator.getState()) === "back") navigator.back();
    else navigator.replace("/map");
  }, [navigator]);
  // El estado marca que se llegó desde la bandeja: volver puede ir atrás sin añadir entradas
  const closeConversation = useCallback(() => {
    if (closeConversationAction(navigator.getState()) === "back") navigator.back();
    else navigator.replace("/messages");
  }, [navigator]);
  const search = useCallback((next: HomeSearch) => launchSearch({ handoff, navigator }, next), [handoff, navigator]);
  const route = resolveRoute(path);
  useFreeZoneTop(zoneRef);

  // El destino del foco solo existe tras pintar el nuevo estado de la barra
  useEffect(() => {
    if (!session.focusRequest) return;
    const target = session.focusRequest.target === "login" ? loginRef : accountButtonRef;
    target.current?.focus();
  }, [session.focusRequest]);

  // Al cambiar de página el foco va a la zona, para no perderse en un elemento que ya no existe
  useEffect(() => {
    const previous = shownPath.current;
    shownPath.current = path;
    if (movesFocusToZone(previous, path)) zoneRef.current?.focus();
    // Solo al cambiar de ruta: una repetición del efecto (StrictMode) no apaga nada
    if (previous !== path && !proposalSurvives(resolveRoute(path))) endDisplayNameProposal();
  }, [path, endDisplayNameProposal]);

  return (
    <div className="flex h-dvh flex-col">
      <TopBar
        action={topBarAction(session.status)}
        path={path}
        logoutPending={session.logoutPending}
        unreadCount={messaging.unreadCount}
        unreadAnnouncement={messaging.unreadAnnouncement}
        onNavigate={navigator.navigate}
        onLogout={session.logout}
        loginRef={loginRef}
        accountButtonRef={accountButtonRef}
      />
      <ConnectionNotice visible={connectionNoticeVisible(messaging.connection)} />
      {/* Recibe el foco por código y no es un control; el ! es necesario porque la regla global :focus-visible no va en una capa */}
      <div ref={zoneRef} tabIndex={-1} className="notice-host relative min-h-0 flex-1 outline-none!">
        <LogoutNotice notice={session.notice} onRetry={session.logout} onDismiss={session.dismissNotice} />
        <Page
          route={route}
          path={path}
          detailId={route === "assetDetail" || route === "redirectToAssetDetail" ? assetIdOf(path) : null}
          ownAssetId={route === "ownAsset" || route === "redirectToOwnAsset" ? ownAssetIdOf(path) : null}
          justCreated={wasJustCreated(navigator.getState())}
          handoff={handoff}
          onOpenAsset={openAsset}
          onCloseAsset={closeAsset}
          onLeaveToMap={leaveToMap}
          onLeaveAfterLogin={leaveAfterLoginTo}
          onLeaveToLogin={leaveToLogin}
          onLeaveToLoginFrom={leaveToLoginFrom}
          onCloseConversation={closeConversation}
          onNavigate={navigator.navigate}
          onSearch={search}
        />
      </div>
      <div role="status" className="sr-only">
        {session.announcement}
      </div>
    </div>
  );
}
