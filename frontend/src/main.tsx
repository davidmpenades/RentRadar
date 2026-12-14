import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { messagingClient } from "./api/messaging";
import { sessionClient } from "./api/session";
import { AppShell } from "./app/AppShell";
import { createNavigator } from "./app/navigation";
import { redirectTarget } from "./app/route";
import { createSearchHandoff } from "./app/searchHandoff";
import { MessagingProvider } from "./messaging/MessagingProvider";
import { SessionProvider } from "./session/SessionProvider";
import "./styles/index.css";

const root = document.getElementById("root");
if (!root) throw new Error("Falta el contenedor raíz");

const redirect = redirectTarget(window.location.pathname);
if (redirect) window.history.replaceState(null, "", redirect);

const appNavigator = createNavigator({
  history: window.history,
  getPathname: () => window.location.pathname,
  getSearch: () => window.location.search,
  addPopStateListener: (listener) => window.addEventListener("popstate", listener),
});
const searchHandoff = createSearchHandoff();
const logError = (error: unknown) => console.error(error);

createRoot(root).render(
  <StrictMode>
    <SessionProvider client={sessionClient} logError={logError}>
      <MessagingProvider client={messagingClient} whoAmI={sessionClient.whoAmI} logError={logError}>
        <AppShell navigator={appNavigator} handoff={searchHandoff} />
      </MessagingProvider>
    </SessionProvider>
  </StrictMode>,
);
