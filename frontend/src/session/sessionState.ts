import type { LogoutOutcome, WhoAmIResult } from "../api/session";
import { es } from "../i18n/es";

// El email solo lo pinta el perfil: la barra no lo muestra. La propuesta del alias solo vive aquí, en memoria
export type SessionSnapshot =
  | { status: "unknown" }
  | { status: "anonymous" }
  | { status: "authenticated"; email: string; proposeDisplayName: boolean };

export type SessionStatus = SessionSnapshot["status"];

export type TopBarAction = "none" | "anonymous" | "account";

export type LogoutNoticeKind = "logout_failed";

export type SettledLogout = LogoutOutcome | { kind: "failed"; reason: "unexpected" };

export type LogoutResult = {
  // Con un fallo la sesión sigue como estaba, con su email
  endsSession: boolean;
  // El fallo no va a la región global: lo anuncia la propia región del aviso
  announcement: string | null;
  focus: "login" | "account";
  notice: LogoutNoticeKind | null;
};

export function topBarAction(status: SessionStatus): TopBarAction {
  if (status === "anonymous") return "anonymous";
  if (status === "authenticated") return "account";
  return "none";
}

// Una entrada o una salida posteriores saben más que una respuesta que pudo salir antes que ellos
// Quién soy nunca trae la propuesta: tras recargar la página ya no hay nada que proponer
export function sessionAfterWhoAmI(current: SessionSnapshot, result: WhoAmIResult): SessionSnapshot {
  if (current.status !== "unknown") return current;
  return result.status === "authenticated"
    ? { status: "authenticated", email: result.email, proposeDisplayName: false }
    : result;
}

export function withoutProposal(session: SessionSnapshot): SessionSnapshot {
  return session.status === "authenticated" && session.proposeDisplayName
    ? { ...session, proposeDisplayName: false }
    : session;
}

type LoadSessionStatusOptions = {
  whoAmI: (signal?: AbortSignal) => Promise<WhoAmIResult>;
  signal: AbortSignal;
  logError: (error: unknown) => void;
};

// null si se canceló: el resultado de una petición cancelada nunca se aplica, ni aunque llegue
export async function loadSessionStatus({
  whoAmI,
  signal,
  logError,
}: LoadSessionStatusOptions): Promise<WhoAmIResult | null> {
  try {
    const result = await whoAmI(signal);
    return signal.aborted ? null : result;
  } catch (error) {
    if (signal.aborted) return null;
    // whoAmI ya resuelve la red y el tiempo vencido: lo que rechaza es un fallo del código
    logError(error);
    return { status: "anonymous" };
  }
}

// Un rechazo del cliente no puede dejar un envío bloqueado; se registra el error, nunca lo que lleva la llamada
export async function settleUnexpected<Outcome>(
  run: () => Promise<Outcome>,
  logError: (error: unknown) => void,
): Promise<Outcome | { kind: "failed"; reason: "unexpected" }> {
  try {
    return await run();
  } catch (error) {
    logError(error);
    return { kind: "failed", reason: "unexpected" };
  }
}

// Tras un fallo o un tiempo vencido no se pregunta quién soy: reintentar sin sesión también sale bien
export function logoutResult(outcome: SettledLogout): LogoutResult {
  if (outcome.kind === "loggedOut") {
    return { endsSession: true, announcement: es.session.loggedOut, focus: "login", notice: null };
  }
  return { endsSession: false, announcement: null, focus: "account", notice: "logout_failed" };
}

// Cerrar el aviso no cambia la sesión ni lo que se anuncia: solo lo retira y devuelve el foco al botón de la cuenta
export function dismissResult(): { notice: null; focus: "account" } {
  return { notice: null, focus: "account" };
}

const AUTHENTICATED_ANNOUNCEMENT = { loggedIn: es.session.loggedIn } as const;

// El registro ya no abre sesión: solo la entrada deja la sesión abierta
export function authenticatedResult(
  how: keyof typeof AUTHENTICATED_ANNOUNCEMENT,
  email: string,
  proposeDisplayName: boolean,
): { session: SessionSnapshot; announcement: string } {
  return {
    session: { status: "authenticated", email, proposeDisplayName },
    announcement: AUTHENTICATED_ANNOUNCEMENT[how],
  };
}

// La sesión dejó de valer en el servidor: se olvida el email y se avisa
export function expiredResult(): { session: SessionSnapshot; announcement: string } {
  return { session: { status: "anonymous" }, announcement: es.session.expired };
}

export function shouldLeaveAuthForm(status: SessionStatus): boolean {
  return status === "authenticated";
}
