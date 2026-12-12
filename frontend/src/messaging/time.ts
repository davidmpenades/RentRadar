import { es } from "../i18n/es";

const TIME_ZONE = "Europe/Madrid";
const DAY_MS = 86_400_000;

const dayParts = new Intl.DateTimeFormat("en-CA", { timeZone: TIME_ZONE, year: "numeric", month: "2-digit", day: "2-digit" });
const timeOfDay = new Intl.DateTimeFormat("es-ES", { timeZone: TIME_ZONE, hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const shortDay = new Intl.DateTimeFormat("es-ES", { timeZone: TIME_ZONE, day: "numeric", month: "short" });
const shortDayWithYear = new Intl.DateTimeFormat("es-ES", { timeZone: TIME_ZONE, day: "numeric", month: "short", year: "numeric" });
const longDay = new Intl.DateTimeFormat("es-ES", { timeZone: TIME_ZONE, weekday: "long", day: "numeric", month: "long" });
const longDayWithYear = new Intl.DateTimeFormat("es-ES", {
  timeZone: TIME_ZONE,
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});

// Los instantes llegan como texto ISO del servidor; el reloj entra siempre como parámetro
const toDate = (value: string | Date) => (typeof value === "string" ? new Date(value) : value);

// Día de calendario de Madrid como AAAA-MM-DD
export function dayKey(value: string | Date): string {
  return dayParts.format(toDate(value));
}

// Días de calendario entre dos claves: no depende de que el día tenga 23, 24 o 25 horas
function daysBetween(laterKey: string, earlierKey: string): number {
  return (Date.parse(laterKey) - Date.parse(earlierKey)) / DAY_MS;
}

export function formatMessageTime(iso: string): string {
  return timeOfDay.format(toDate(iso));
}

// Hoy da la hora; otro día, el día (con el año si no es el actual)
export function formatInboxTime(iso: string, now: Date): string {
  const key = dayKey(iso);
  const today = dayKey(now);
  if (key === today) return formatMessageTime(iso);
  const sameYear = key.slice(0, 4) === today.slice(0, 4);
  return (sameYear ? shortDay : shortDayWithYear).format(toDate(iso));
}

// Separador de día del historial: «Hoy», «Ayer» o el día de la semana con su fecha
export function formatDayLabel(iso: string, now: Date): string {
  const key = dayKey(iso);
  const today = dayKey(now);
  if (key === today) return es.messaging.day.today;
  if (daysBetween(today, key) === 1) return es.messaging.day.yesterday;
  const sameYear = key.slice(0, 4) === today.slice(0, 4);
  return (sameYear ? longDay : longDayWithYear).format(toDate(iso));
}
