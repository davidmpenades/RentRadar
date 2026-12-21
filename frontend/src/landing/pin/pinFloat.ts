// El ciclo y el recorrido se copian en cover.css (animación del pin y de las ondas); pinFloat.test lo vigila
export const FLOAT_PERIOD_SECONDS = 2.4;
export const FLOAT_RISE_PERCENT = 3;

// Altura del pin entre 0 (abajo, en reposo) y 1 (arriba), con la curva senoidal de la animación CSS
export function pinRise(elapsedSeconds: number): number {
  return (1 - Math.cos((2 * Math.PI * elapsedSeconds) / FLOAT_PERIOD_SECONDS)) / 2;
}
