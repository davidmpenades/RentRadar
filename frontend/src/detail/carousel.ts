import { es } from "../i18n/es";

// Una función como reemplazo: un título con "$&" no se interpreta como patrón de sustitución
function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (placeholder, name: string) => String(values[name] ?? placeholder));
}

export function visibleSlide(scrollLeft: number, width: number, count: number): number {
  if (width <= 0 || count <= 0) return 0;
  return Math.min(count - 1, Math.max(0, Math.round(scrollLeft / width)));
}

// La nueva foto para una flecha, sin dar la vuelta en los extremos; null si la tecla no es de las del carrusel
export function stepSlide(index: number, count: number, key: string): number | null {
  if (key === "ArrowRight") return Math.min(count - 1, index + 1);
  if (key === "ArrowLeft") return Math.max(0, index - 1);
  return null;
}

// La visible y sus vecinas se suman a las que ya se cargaron: volver atrás no las descarga
export function slidesToLoad(loaded: ReadonlySet<number>, visible: number, count: number): ReadonlySet<number> {
  const wanted = new Set(loaded);
  for (const index of [visible - 1, visible, visible + 1]) {
    if (index >= 0 && index < count) wanted.add(index);
  }
  return wanted;
}

// Con el movimiento reducido pedido por la persona, la foto cambia sin animar
export function scrollBehaviorFor(reducedMotion: boolean): "instant" | "smooth" {
  return reducedMotion ? "instant" : "smooth";
}

export function positionText(n: number, m: number): string {
  return fill(es.detail.carousel.position, { n, m });
}

export function slideLabel(n: number, m: number): string {
  return fill(es.detail.carousel.slideLabel, { n, m });
}

export function photoAlt(n: number, m: number, title: string): string {
  return fill(es.detail.carousel.alt, { n, m, title });
}

export function unavailablePhotoText(n: number, m: number): string {
  return fill(es.detail.carousel.unavailable, { n, m });
}
