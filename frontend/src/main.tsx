import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { sessionClient } from "./api/session";
import { AppShell } from "./app/AppShell";
import { createNavigator } from "./app/navigation";
import { redirectTarget } from "./app/route";
import { createSearchHandoff } from "./app/searchHandoff";
import { SessionProvider } from "./session/SessionProvider";
import "./styles/index.css";

const root = document.getElementById("root");
if (!root) throw new Error("Falta el contenedor raíz");

const redirect = redirectTarget(window.location.pathname);
if (redirect) window.history.replaceState(null, "", redirect);

const appNavigator = createNavigator({
  history: window.history,
  getPathname: () => window.location.pathname,
  addPopStateListener: (listener) => window.addEventListener("popstate", listener),
});
const searchHandoff = createSearchHandoff();
const logError = (error: unknown) => console.error(error);

createRoot(root).render(
  <StrictMode>
    <SessionProvider client={sessionClient} logError={logError}>
      <AppShell navigator={appNavigator} handoff={searchHandoff} />
    </SessionProvider>
  </StrictMode>,
);
