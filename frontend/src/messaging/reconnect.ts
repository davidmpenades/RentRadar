export const MAX_DELAY_MS = 30_000;
const BASE_DELAY_MS = 1_000;
// Una conexión abierta tanto tiempo ya no cuenta como un intento fallido
export const STABLE_AFTER_MS = 10_000;

const REJECTION_CODES = { first: 4400, last: 4499 };
const LIFETIME_CODE = 4000;

// Espera exponencial con variación aleatoria completa: entre 0 y el techo del intento
export function reconnectDelay(attempt: number, random: () => number): number {
  const exponent = Number.isFinite(attempt) && attempt > 0 ? Math.min(Math.floor(attempt), 30) : 0;
  return Math.floor(random() * Math.min(MAX_DELAY_MS, BASE_DELAY_MS * 2 ** exponent));
}

export type CloseAction = "stop" | "retryNow" | "retry";

export function closeAction(code: number): CloseAction {
  if (code >= REJECTION_CODES.first && code <= REJECTION_CODES.last) return "stop";
  if (code === LIFETIME_CODE) return "retryNow";
  return "retry";
}

// Con la pestaña oculta o sin red no se intenta nada: se espera a verla o a que vuelva la red
export function shouldReconnectNow({ hidden, online }: { hidden: boolean; online: boolean }): boolean {
  return !hidden && online;
}
